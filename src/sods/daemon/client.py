'''Client side of the daemon protocol.'''

from __future__ import annotations

import base64
import json
import socket
import ssl
import stat
from collections.abc import Iterable
from pathlib import Path

from sods.core.hashing import Hash, HashAlgorithm
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.daemon.errors import DaemonError
from sods.daemon.protocol import build_result_from_payload, path_info_from_payload
from sods.engine.build import BuildResult
from sods.store.nar import dump_path
from sods.store.store import GcResult, PathInfo, VerifyIssue

_LONG_OPERATIONS = frozenset(
  {
    'add_nar_to_store',
    'add_data_to_store',
    'import_nar',
    'export_nar',
    'collect_garbage',
    'verify',
    'query_all_valid_paths',
  }
)

_UPLOAD_OPERATIONS = frozenset({'add_nar_to_store', 'add_data_to_store', 'import_nar'})


def _path_set(values: object, store_dir: str, operation: str) -> frozenset[StorePath]:
  if not isinstance(values, list):
    raise DaemonError(f'invalid {operation} response')
  try:
    return frozenset(StorePath.parse(str(value), store_dir) for value in values)
  except (TypeError, ValueError) as error:
    raise DaemonError(f'invalid {operation} response: {error}') from error


def _read_line(connection: socket.socket, limit: int = 8192) -> bytes:
  data = bytearray()
  while b'\n' not in data:
    chunk = connection.recv(4096)
    if not chunk:
      break
    data.extend(chunk)
    if len(data) > limit:
      raise DaemonError('daemon response too large')
  return bytes(data).partition(b'\n')[0].strip()


class DaemonStore:
  '''A ``Store`` implementation backed by a Unix-socket daemon.'''

  def __init__(
    self,
    socket_path: Path | str | None = None,
    *,
    tls_host: str | None = None,
    tls_port: int | None = None,
    tls_token: str | None = None,
    tls_ca: Path | str | None = None,
    timeout: float = 30.0,
    operation_timeout: float = 600.0,
    build_timeout: float = 3600.0,
  ) -> None:
    if tls_host is not None:
      if tls_port is None or tls_token is None:
        raise DaemonError('TLS needs a port and a token')
      self._tls_host: str | None = tls_host
      self._tls_port: int = tls_port
      self._tls_token: str = tls_token
      self._tls_ca = Path(tls_ca) if tls_ca is not None else None
      self.socket_path = Path()
    else:
      if socket_path is None:
        raise DaemonError('a Unix socket path or TLS endpoint is required')
      self._tls_host = None
      self._tls_port = 0
      self._tls_token = ''
      self._tls_ca = None
      self.socket_path = Path(socket_path)
    self.timeout = timeout
    self.operation_timeout = operation_timeout
    self.build_timeout = build_timeout
    self._max_upload_bytes: int | None = None
    self.store_dir: str = str(self._call('store_dir'))

  def _connection(self, timeout: float) -> socket.socket:
    if self._tls_host is not None:
      raw = socket.create_connection((self._tls_host, self._tls_port), timeout=timeout)
      if self._tls_ca is not None:
        context = ssl.create_default_context(cafile=str(self._tls_ca))
      else:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
      try:
        connection = context.wrap_socket(raw, server_hostname=self._tls_host)
      except (OSError, ssl.SSLError):
        raw.close()
        raise
      connection.settimeout(timeout)
      connection.sendall(b'AUTH ' + self._tls_token.encode('utf-8') + b'\n')
      reply = _read_line(connection)
      if reply != b'OK':
        connection.close()
        raise DaemonError('TLS daemon authentication failed')
      return connection
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(timeout)
    connection.connect(str(self.socket_path))
    return connection

  def _request(
    self, operation: str, payload: dict[str, object], body: bytes = b''
  ) -> object:
    request = {'op': operation, **payload}
    if operation in _UPLOAD_OPERATIONS:
      request['size'] = len(body)
    if operation == 'build':
      timeout = self.build_timeout
    elif operation in _LONG_OPERATIONS:
      timeout = self.operation_timeout
    else:
      timeout = self.timeout
    try:
      connection = self._connection(timeout)
      try:
        connection.sendall(json.dumps(request).encode('utf-8') + b'\n')
        if body:
          connection.sendall(body)
        data = bytearray()
        while b'\n' not in data:
          chunk = connection.recv(65536)
          if not chunk:
            break
          data.extend(chunk)
          if len(data) > 8 * 1024 * 1024:
            raise DaemonError('daemon response too large')
      finally:
        connection.close()
    except OSError as error:
      raise DaemonError(f'cannot reach daemon: {error}') from error
    line, _, _ = bytes(data).partition(b'\n')
    try:
      response = json.loads(line.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
      raise DaemonError(f'invalid daemon response: {error}') from error
    if not isinstance(response, dict):
      raise DaemonError('invalid daemon response')
    if not response.get('ok'):
      raise DaemonError(str(response.get('error', 'daemon error')))
    return response.get('value')

  def _call(self, operation: str, **payload: object) -> object:
    return self._request(operation, payload)

  def _upload(self, operation: str, body: bytes, **payload: object) -> object:
    return self._request(operation, payload, body)

  def _upload_limit(self) -> int:
    '''Return the daemon's upload bound, cached after the first upload.'''
    if self._max_upload_bytes is None:
      payload = self._call('limits')
      if not isinstance(payload, dict):
        raise DaemonError('invalid limits response')
      try:
        self._max_upload_bytes = int(str(payload['max_upload_bytes']))
      except (KeyError, TypeError, ValueError) as error:
        raise DaemonError(f'invalid limits response: {error}') from error
    return self._max_upload_bytes

  def is_valid_path(self, path: StorePath) -> bool:
    return bool(self._call('is_valid_path', path=str(path)))

  def query_path_info(self, path: StorePath) -> PathInfo | None:
    payload = self._call('query_path_info', path=str(path))
    if payload is None:
      return None
    if not isinstance(payload, dict):
      raise DaemonError('invalid path info response')
    try:
      return path_info_from_payload(payload, self.store_dir)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid path info response: {error}') from error

  def query_all_valid_paths(self) -> frozenset[StorePath]:
    return _path_set(self._call('query_all_valid_paths'), self.store_dir, 'path list')

  def add_text_to_store(
    self,
    name: str,
    text: str | bytes | Text,
    *,
    references: Iterable[StorePath] = (),
  ) -> StorePath:
    if isinstance(text, Text):
      data = text.value.encode('utf-8')
      resolved = frozenset(references) | text.context
    elif isinstance(text, str):
      data = text.encode('utf-8')
      resolved = frozenset(references)
    elif isinstance(text, bytes):
      data = text
      resolved = frozenset(references)
    else:
      raise TypeError('text must be str, bytes, or Text')
    value = self._call(
      'add_text_to_store',
      name=name,
      data=base64.b64encode(data).decode('ascii'),
      references=sorted(str(reference) for reference in resolved),
    )
    return StorePath.parse(str(value), self.store_dir)

  def add_path_to_store(
    self,
    name: str,
    source: Path,
    *,
    recursive: bool = True,
    references: Iterable[StorePath] | None = None,
    content_hash: Hash | None = None,
  ) -> StorePath:
    '''Upload the path contents; the daemon never reads a client path.'''
    if content_hash is not None and content_hash.algorithm is not HashAlgorithm.SHA256:
      raise DaemonError('daemon store cannot store non-SHA256 fixed outputs')
    source = Path(source)
    if not source.exists() and not source.is_symlink():
      raise FileNotFoundError(source)
    if not recursive:
      if references is not None:
        raise ValueError('flat fixed outputs cannot carry references')
      if source.is_symlink() or not source.is_file():
        raise ValueError('flat fixed outputs must be regular files')
      return self.add_data_to_store(
        name,
        source.read_bytes(),
        executable=bool(source.stat().st_mode & stat.S_IXUSR),
      )
    return self.add_nar_to_store(name, dump_path(source), references=references)

  def add_nar_to_store(
    self,
    name: str,
    nar: bytes,
    *,
    references: Iterable[StorePath] | None = None,
  ) -> StorePath:
    limit = self._upload_limit()
    if len(nar) > limit:
      raise DaemonError(f'upload size must be between 0 and {limit} bytes')
    value = self._upload(
      'add_nar_to_store',
      nar,
      name=name,
      references=(
        None
        if references is None
        else sorted(str(reference) for reference in references)
      ),
    )
    return StorePath.parse(str(value), self.store_dir)

  def add_data_to_store(
    self, name: str, data: bytes, *, executable: bool = False
  ) -> StorePath:
    limit = self._upload_limit()
    if len(data) > limit:
      raise DaemonError(f'upload size must be between 0 and {limit} bytes')
    value = self._upload(
      'add_data_to_store',
      data,
      name=name,
      executable=executable,
    )
    return StorePath.parse(str(value), self.store_dir)

  def export_nar(self, path: StorePath) -> bytes:
    '''Download the NAR of a valid path from the daemon.'''
    request = {'op': 'export_nar', 'path': str(path)}
    try:
      with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(self.operation_timeout)
        connection.connect(str(self.socket_path))
        connection.sendall(json.dumps(request).encode('utf-8') + b'\n')
        data = bytearray()
        while b'\n' not in data:
          chunk = connection.recv(65536)
          if not chunk:
            break
          data.extend(chunk)
          if len(data) > 8 * 1024 * 1024:
            raise DaemonError('daemon response header too large')
        line, _, rest = bytes(data).partition(b'\n')
        try:
          response = json.loads(line.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
          raise DaemonError(f'invalid daemon response: {error}') from error
        if not isinstance(response, dict):
          raise DaemonError('invalid daemon response')
        if not response.get('ok'):
          raise DaemonError(str(response.get('error', 'daemon error')))
        value = response.get('value')
        if not isinstance(value, dict):
          raise DaemonError('invalid NAR export response')
        try:
          size = int(str(value['size']))
        except (KeyError, TypeError, ValueError) as error:
          raise DaemonError(f'invalid NAR export size: {error}') from error
        body = bytearray(rest)
        while len(body) < size:
          chunk = connection.recv(65536)
          if not chunk:
            break
          body.extend(chunk)
        if len(body) != size:
          raise DaemonError('truncated NAR export')
        return bytes(body)
    except OSError as error:
      raise DaemonError(f'cannot reach daemon: {error}') from error

  def import_nar(
    self,
    path: StorePath,
    nar: bytes,
    references: Iterable[StorePath],
    *,
    deriver: StorePath | None = None,
  ) -> PathInfo:
    '''Upload a NAR and register it at ``path`` in the daemon store.'''
    limit = self._upload_limit()
    if len(nar) > limit:
      raise DaemonError(f'upload size must be between 0 and {limit} bytes')
    payload = self._upload(
      'import_nar',
      nar,
      path=str(path),
      references=sorted(str(reference) for reference in references),
      deriver=str(deriver) if deriver is not None else None,
    )
    if not isinstance(payload, dict):
      raise DaemonError('invalid import response')
    try:
      return path_info_from_payload(payload, self.store_dir)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid import response: {error}') from error

  def register_path(
    self,
    path: StorePath,
    references: frozenset[StorePath],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> PathInfo:
    return self.register_paths(
      [(path, references)],
      deriver=deriver,
      ultimate=ultimate,
      allow_self_references=allow_self_references,
    )[0]

  def register_paths(
    self,
    outputs: Iterable[tuple[StorePath, frozenset[StorePath]]],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> tuple[PathInfo, ...]:
    entries = [
      (
        str(path),
        sorted(str(reference) for reference in references),
      )
      for path, references in outputs
    ]
    payload = self._call(
      'register_paths',
      entries=entries,
      deriver=str(deriver) if deriver is not None else None,
      ultimate=ultimate,
      allow_self_references=allow_self_references,
    )
    if not isinstance(payload, list):
      raise DaemonError('invalid registration response')
    try:
      return tuple(path_info_from_payload(item, self.store_dir) for item in payload)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid registration response: {error}') from error

  def references(self, path: StorePath) -> frozenset[StorePath]:
    return _path_set(
      self._call('references', path=str(path)), self.store_dir, 'references'
    )

  def build(self, path: StorePath, *, check: bool = False) -> BuildResult:
    '''Ask the daemon to build a registered derivation.'''
    payload = self._call('build', path=str(path), check=check)
    if not isinstance(payload, dict):
      raise DaemonError('invalid build response')
    try:
      return build_result_from_payload(payload, self.store_dir)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid build response: {error}') from error

  def referrers(self, path: StorePath) -> frozenset[StorePath]:
    return _path_set(
      self._call('referrers', path=str(path)), self.store_dir, 'referrers'
    )

  def closure(self, paths: Iterable[StorePath]) -> frozenset[StorePath]:
    return _path_set(
      self._call('closure', paths=sorted(str(path) for path in paths)),
      self.store_dir,
      'closure',
    )

  def verify(self) -> tuple[VerifyIssue, ...]:
    payload = self._call('verify')
    if not isinstance(payload, list):
      raise DaemonError('invalid verify response')
    try:
      return tuple(
        VerifyIssue(
          StorePath.parse(str(item['path']), self.store_dir),
          str(item['message']),
        )
        for item in payload
      )
    except (AttributeError, KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid verify response: {error}') from error

  def collect_garbage(
    self, roots: Iterable[StorePath], *, collect_all: bool = False
  ) -> GcResult:
    payload = self._call(
      'collect_garbage',
      roots=sorted(str(root) for root in roots),
      collect_all=collect_all,
    )
    if not isinstance(payload, dict):
      raise DaemonError('invalid GC response')
    removed = payload.get('removed')
    if not isinstance(removed, list):
      raise DaemonError('invalid GC removed list')
    try:
      paths = tuple(StorePath.parse(str(path), self.store_dir) for path in removed)
      bytes_freed = int(str(payload['bytes_freed']))
    except (KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid GC response: {error}') from error
    return GcResult(paths, bytes_freed)

  def close(self) -> None:
    '''The client is connection-per-call; nothing to close.'''

  def __enter__(self) -> DaemonStore:
    return self

  def __exit__(self, *arguments: object) -> None:
    self.close()
