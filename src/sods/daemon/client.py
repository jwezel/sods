'''Client side of the daemon protocol.'''

from __future__ import annotations

import base64
import json
import socket
from collections.abc import Iterable
from pathlib import Path

from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.daemon.errors import DaemonError
from sods.daemon.protocol import path_info_from_payload
from sods.store.store import GcResult, PathInfo, VerifyIssue

_LONG_OPERATIONS = frozenset(
  {
    'add_path_to_store',
    'register_paths',
    'collect_garbage',
    'verify',
    'query_all_valid_paths',
  }
)


def _path_set(values: object, store_dir: str, operation: str) -> frozenset[StorePath]:
  if not isinstance(values, list):
    raise DaemonError(f'invalid {operation} response')
  try:
    return frozenset(StorePath.parse(str(value), store_dir) for value in values)
  except (TypeError, ValueError) as error:
    raise DaemonError(f'invalid {operation} response: {error}') from error


class DaemonStore:
  '''A ``Store`` implementation backed by a Unix-socket daemon.'''

  def __init__(
    self,
    socket_path: Path | str,
    *,
    timeout: float = 30.0,
    operation_timeout: float = 600.0,
  ) -> None:
    self.socket_path = Path(socket_path)
    self.timeout = timeout
    self.operation_timeout = operation_timeout
    self.store_dir: str = str(self._call('store_dir'))

  def _call(self, operation: str, **payload: object) -> object:
    request = {'op': operation, **payload}
    timeout = self.operation_timeout if operation in _LONG_OPERATIONS else self.timeout
    try:
      with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(timeout)
        connection.connect(str(self.socket_path))
        connection.sendall(json.dumps(request).encode('utf-8') + b'\n')
        data = bytearray()
        while b'\n' not in data:
          chunk = connection.recv(65536)
          if not chunk:
            break
          data.extend(chunk)
          if len(data) > 8 * 1024 * 1024:
            raise DaemonError('daemon response too large')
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
  ) -> StorePath:
    value = self._call(
      'add_path_to_store',
      name=name,
      source=str(source),
      recursive=recursive,
      references=(
        None
        if references is None
        else sorted(str(reference) for reference in references)
      ),
    )
    return StorePath.parse(str(value), self.store_dir)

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
