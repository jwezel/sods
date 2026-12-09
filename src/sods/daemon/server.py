'''A small Unix-socket daemon around a LocalStore.'''

from __future__ import annotations

import base64
import json
import os
import socket
import threading
from pathlib import Path

from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.daemon.protocol import gc_result_payload, issues_payload, path_info_payload
from sods.store.store import LocalStore


class DaemonError(SodsError):
  '''The daemon rejected a request or could not be reached.'''


class DaemonServer:
  '''Serve store operations over a Unix socket.

  Requests are handled sequentially.  The socket directory is private to the
  user; there is no authentication yet, so this is a single-user daemon.
  '''

  def __init__(self, store: LocalStore, socket_path: Path) -> None:
    self.store = store
    self.socket_path = Path(socket_path)
    self._socket: socket.socket | None = None
    self._thread: threading.Thread | None = None
    self._ready = threading.Event()
    self._stop = threading.Event()

  def start(self) -> None:
    '''Start the accept loop in a background thread.'''
    self._thread = threading.Thread(
      target=self.serve_forever, name='sods-daemon', daemon=True
    )
    self._thread.start()
    if not self._ready.wait(timeout=5):
      raise DaemonError('daemon did not become ready')

  def serve_forever(self) -> None:
    '''Bind the socket and serve until ``shutdown``.'''
    self._bind()
    self._ready.set()
    assert self._socket is not None
    while not self._stop.is_set():
      try:
        connection, _ = self._socket.accept()
      except OSError:
        break
      with connection:
        try:
          self._serve_connection(connection)
        except (OSError, ValueError, SodsError):
          continue

  def shutdown(self) -> None:
    '''Stop the server and remove the socket.'''
    self._stop.set()
    if self._socket is not None:
      try:
        self._socket.close()
      except OSError:
        pass
    if self._thread is not None:
      self._thread.join(timeout=5)
    try:
      self.socket_path.unlink()
    except OSError:
      pass

  def _bind(self) -> None:
    self.socket_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
      if self.socket_path.exists() or self.socket_path.is_symlink():
        self.socket_path.unlink()
      server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
      server.bind(str(self.socket_path))
      os.chmod(self.socket_path, 0o600)
      server.listen(16)
      self._socket = server
    except OSError as error:
      raise DaemonError(f'cannot bind daemon socket: {error}') from error

  def _serve_connection(self, connection: socket.socket) -> None:
    data = bytearray()
    while b'\n' not in data:
      chunk = connection.recv(65536)
      if not chunk:
        return
      data.extend(chunk)
      if len(data) > 8 * 1024 * 1024:
        self._send(connection, {'ok': False, 'error': 'request too large'})
        return
    line, _, _ = bytes(data).partition(b'\n')
    try:
      request = json.loads(line.decode('utf-8'))
      value = self._dispatch(request)
      self._send(connection, {'ok': True, 'value': value})
    except (OSError, ValueError, SodsError) as error:
      self._send(connection, {'ok': False, 'error': str(error)})

  def _send(self, connection: socket.socket, payload: dict[str, object]) -> None:
    connection.sendall(json.dumps(payload).encode('utf-8') + b'\n')

  def _dispatch(self, request: dict[str, object]) -> object:
    operation = request.get('op')
    if operation == 'store_dir':
      return self.store.store_dir
    if operation == 'is_valid_path':
      return self.store.is_valid_path(self._path(request, 'path'))
    if operation == 'query_path_info':
      info = self.store.query_path_info(self._path(request, 'path'))
      return path_info_payload(info) if info is not None else None
    if operation == 'query_all_valid_paths':
      return sorted(str(path) for path in self.store.query_all_valid_paths())
    if operation == 'add_text_to_store':
      data = base64.b64decode(str(request['data']), validate=True)
      references = self._paths(request.get('references', []))
      return str(
        self.store.add_text_to_store(str(request['name']), data, references=references)
      )
    if operation == 'add_path_to_store':
      raw_references = request.get('references')
      references = None if raw_references is None else self._paths(raw_references)
      return str(
        self.store.add_path_to_store(
          str(request['name']),
          Path(str(request['source'])),
          recursive=bool(request.get('recursive', True)),
          references=references,
        )
      )
    if operation == 'register_paths':
      entries = request.get('entries')
      if not isinstance(entries, list):
        raise ValueError('register_paths needs an entries list')
      parsed = []
      for entry in entries:
        path, references = entry
        parsed.append(
          (StorePath.parse(str(path), self.store.store_dir), self._paths(references))
        )
      deriver = request.get('deriver')
      infos = self.store.register_paths(
        parsed,
        deriver=(
          StorePath.parse(str(deriver), self.store.store_dir) if deriver else None
        ),
        ultimate=bool(request.get('ultimate', True)),
        allow_self_references=bool(request.get('allow_self_references', False)),
      )
      return [path_info_payload(info) for info in infos]
    if operation in {'references', 'referrers'}:
      path = self._path(request, 'path')
      values = (
        self.store.references(path)
        if operation == 'references'
        else self.store.referrers(path)
      )
      return sorted(str(reference) for reference in values)
    if operation == 'closure':
      roots = self._paths(request.get('paths', []))
      return sorted(str(path) for path in self.store.closure(roots))
    if operation == 'verify':
      return issues_payload(self.store.verify())
    if operation == 'collect_garbage':
      roots = self._paths(request.get('roots', []))
      result = self.store.collect_garbage(
        roots, collect_all=bool(request.get('collect_all', False))
      )
      return gc_result_payload(result)
    raise ValueError(f'unknown daemon operation: {operation!r}')

  def _path(self, request: dict[str, object], key: str) -> StorePath:
    return StorePath.parse(str(request[key]), self.store.store_dir)

  def _paths(self, values: object) -> tuple[StorePath, ...]:
    if not isinstance(values, list):
      raise ValueError('expected a list of store paths')
    return tuple(StorePath.parse(str(value), self.store.store_dir) for value in values)
