'''A small Unix-socket daemon around a LocalStore.'''

from __future__ import annotations

import base64
import json
import os
import socket
import stat
import threading
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.daemon.errors import DaemonError
from sods.daemon.peer import (
  PeerCredentials,
  PeerPolicy,
  peer_credentials,
  peer_credentials_supported,
)
from sods.daemon.protocol import (
  NarExport,
  build_result_payload,
  gc_result_payload,
  issues_payload,
  nar_export_payload,
  path_info_payload,
)
from sods.drv.canonical import read_drv
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox, Sandbox
from sods.store.locking import LockedStore
from sods.store.store import Store

_MAX_REQUEST_BYTES = 8 * 1024 * 1024
_UPLOAD_OPERATIONS = frozenset({'add_nar_to_store', 'add_data_to_store', 'import_nar'})


class DaemonServer:
  '''Serve store operations over a Unix socket.

  Each connection runs in its own thread.  Store access is serialised per
  operation, so queries can proceed between the store calls of a build; builds
  themselves are serialised and exclude GC.  Peers are identified with
  ``SO_PEERCRED``; by default only the daemon's own user may connect, and
  ``PeerPolicy`` can allow extra UIDs or groups.  Builds run in the daemon so a
  multi-user store is not built by the clients.
  '''

  def __init__(
    self,
    store: Store,
    socket_path: Path,
    *,
    connection_timeout: float = 5.0,
    peer_policy: PeerPolicy | None = None,
    socket_group: int | None = None,
    socket_mode: int | None = None,
    sandbox_factory: Callable[[], Sandbox] | None = None,
    log_dir: Path | None = None,
    max_upload_bytes: int = 256 * 1024 * 1024,
    max_connections: int = 32,
  ) -> None:
    self.store = store if isinstance(store, LockedStore) else LockedStore(store)
    self.socket_path = Path(socket_path)
    self.connection_timeout = connection_timeout
    self.peer_policy = peer_policy or PeerPolicy()
    self.socket_group = socket_group
    self.socket_mode = socket_mode
    self.sandbox_factory = sandbox_factory or BwrapSandbox
    self.log_dir = Path(log_dir) if log_dir is not None else None
    self.max_upload_bytes = max_upload_bytes
    self.max_connections = max_connections
    self._connections = threading.BoundedSemaphore(max_connections)
    self._workers: set[threading.Thread] = set()
    self._workers_lock = threading.Lock()
    self._build_lock = threading.Lock()
    self._socket: socket.socket | None = None
    self._thread: threading.Thread | None = None
    self._ready = threading.Event()
    self._stop = threading.Event()
    self._startup_error: BaseException | None = None
    self._socket_identity: tuple[int, int] | None = None

  def start(self) -> None:
    '''Start the accept loop in a background thread.

    The store must have been opened with ``cross_thread=True`` because the
    serving thread uses a connection created by the caller.
    '''
    self._thread = threading.Thread(
      target=self.serve_forever, name='sods-daemon', daemon=True
    )
    self._thread.start()
    if not self._ready.wait(timeout=5):
      raise DaemonError('daemon did not become ready')
    if self._startup_error is not None:
      error = self._startup_error
      self._startup_error = None
      raise DaemonError(f'daemon failed to start: {error}') from error

  def bind(self) -> None:
    '''Bind the socket without serving.

    Callers that need to report readiness can bind first and only announce the
    socket once this returns.  ``serve_forever`` binds on demand if needed.
    '''
    if self._socket is None:
      self._bind()

  def serve_forever(self) -> None:
    '''Bind the socket if needed and serve until ``shutdown``.'''
    if self._socket is None:
      try:
        self._bind()
      except BaseException as error:
        self._startup_error = error
        self._ready.set()
        return
    self._ready.set()
    assert self._socket is not None
    while not self._stop.is_set():
      try:
        connection, _ = self._socket.accept()
      except OSError:
        self._stop.set()
        break
      try:
        credentials = peer_credentials(connection)
      except DaemonError:
        connection.close()
        continue
      if not self.peer_policy.allows(credentials, os.geteuid()):
        self._deny(connection, 'permission denied')
        continue
      if not self._connections.acquire(blocking=False):
        self._deny(connection, 'too many connections')
        continue
      worker = threading.Thread(
        target=self._handle_connection,
        args=(connection, credentials),
        name='sods-connection',
        daemon=True,
      )
      with self._workers_lock:
        self._workers.add(worker)
      try:
        worker.start()
      except BaseException:
        with self._workers_lock:
          self._workers.discard(worker)
        self._connections.release()
        connection.close()
        raise
    self._join_workers()
    self._remove_own_socket()

  def _deny(self, connection: socket.socket, message: str) -> None:
    '''Send an error and drain the request so the close is not a reset.'''
    try:
      self._send(connection, {'ok': False, 'error': message})
      connection.shutdown(socket.SHUT_WR)
      connection.settimeout(0.2)
      while connection.recv(65536):
        pass
    except OSError:
      pass
    finally:
      connection.close()

  def _handle_connection(
    self, connection: socket.socket, credentials: PeerCredentials
  ) -> None:
    try:
      with connection:
        self._serve_connection(connection, credentials)
    except Exception:
      # One bad connection must not affect other clients.
      pass
    finally:
      self._connections.release()
      with self._workers_lock:
        self._workers.discard(threading.current_thread())

  def _join_workers(self) -> None:
    with self._workers_lock:
      workers = tuple(self._workers)
    for worker in workers:
      worker.join(timeout=5)

  def serve_authenticated(
    self, connection: socket.socket, credentials: PeerCredentials
  ) -> None:
    '''Serve one already-authenticated stream (e.g. a TLS connection).'''
    if not self._connections.acquire(blocking=False):
      self._deny(connection, 'too many connections')
      return
    self._handle_connection(connection, credentials)

  def serve_stream(self, reader: BinaryIO, writer: BinaryIO) -> None:
    '''Serve one JSON request per frame on a byte stream (SSH stdio).'''
    credentials = PeerCredentials(
      pid=os.getpid(),
      uid=os.geteuid(),
      gid=os.getegid(),
      groups=frozenset(os.getgroups()) | {os.getegid()},
    )
    while True:
      try:
        line = reader.readline(_MAX_REQUEST_BYTES + 1)
      except OSError:
        return
      if not line:
        return
      if len(line) > _MAX_REQUEST_BYTES:
        self._stream_error(writer, 'request header too large')
        return
      try:
        request = json.loads(line.decode('utf-8'))
      except ValueError as error:
        self._stream_error(writer, f'invalid request: {error}')
        continue
      if not isinstance(request, dict):
        self._stream_error(writer, 'request must be a JSON object')
        continue
      body = b''
      if request.get('op') in _UPLOAD_OPERATIONS:
        try:
          size = int(request.get('size', -1))
        except (TypeError, ValueError):
          self._stream_error(writer, 'invalid upload size')
          return
        if size < 0 or size > self.max_upload_bytes:
          self._stream_error(
            writer,
            f'upload size must be between 0 and {self.max_upload_bytes} bytes',
          )
          return
        payload = bytearray()
        while len(payload) < size:
          chunk = reader.read(min(65536, size - len(payload)))
          if not chunk:
            self._stream_error(writer, 'truncated upload')
            return
          payload.extend(chunk)
        body = bytes(payload)
      try:
        value = self._dispatch(request, credentials, body)
      except (OSError, ValueError, SodsError) as error:
        self._stream_error(writer, str(error))
        continue
      except Exception as error:
        self._stream_error(writer, f'internal daemon error: {error}')
        continue
      try:
        if isinstance(value, NarExport):
          self._stream_send(writer, {'ok': True, 'value': nar_export_payload(value)})
          writer.write(value.nar)
          writer.flush()
        else:
          self._stream_send(writer, {'ok': True, 'value': value})
      except OSError:
        return

  @staticmethod
  def _stream_send(writer: BinaryIO, payload: dict[str, object]) -> None:
    writer.write(json.dumps(payload).encode('utf-8') + b'\n')
    writer.flush()

  @classmethod
  def _stream_error(cls, writer: BinaryIO, message: str) -> None:
    try:
      cls._stream_send(writer, {'ok': False, 'error': message})
    except OSError:
      pass

  def shutdown(self) -> None:
    '''Stop the server and remove only the socket it created.'''
    self._stop.set()
    if self._socket is not None:
      try:
        self._socket.shutdown(socket.SHUT_RDWR)
      except OSError:
        pass
      try:
        self._socket.close()
      except OSError:
        pass
    if self._thread is not None:
      self._thread.join(timeout=5)
    self._join_workers()
    self._remove_own_socket()

  def _remove_own_socket(self) -> None:
    '''Unlink the socket only while it is still the one this server bound.'''
    if self._socket_identity is None:
      return
    try:
      current = os.stat(self.socket_path, follow_symlinks=False)
    except OSError:
      return
    if (current.st_dev, current.st_ino) != self._socket_identity:
      return
    try:
      self.socket_path.unlink()
    except OSError:
      pass
    self._socket_identity = None

  def _bind(self) -> None:
    if not peer_credentials_supported():
      raise DaemonError('SO_PEERCRED is not available; the daemon is Linux-only')
    parent = self.socket_path.parent
    parent_existed = parent.exists()
    try:
      parent.mkdir(parents=True, exist_ok=True, mode=0o700)
      if self.socket_group is not None:
        if not parent_existed:
          os.chown(parent, -1, self.socket_group)
          os.chmod(parent, 0o750)
        else:
          info = os.stat(parent, follow_symlinks=False)
          reachable = bool(info.st_mode & 0o001) or (
            info.st_gid == self.socket_group and bool(info.st_mode & 0o010)
          )
          if not reachable:
            raise DaemonError(
              f'socket directory {parent} is not traversable by group '
              f'{self.socket_group}'
            )
    except OSError as error:
      raise DaemonError(f'cannot prepare socket directory: {error}') from error
    try:
      self._remove_stale_socket()
      server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
      try:
        server.bind(str(self.socket_path))
      except OSError:
        server.close()
        raise
      self._socket = server
      info = os.stat(self.socket_path, follow_symlinks=False)
      self._socket_identity = (info.st_dev, info.st_ino)
      if self.socket_group is not None:
        os.chown(self.socket_path, -1, self.socket_group)
      mode = self.socket_mode
      if mode is None:
        mode = 0o660 if self.socket_group is not None else 0o600
      os.chmod(self.socket_path, mode)
      server.listen(16)
    except OSError as error:
      if self._socket is not None:
        try:
          self._socket.close()
        except OSError:
          pass
        self._socket = None
      self._remove_own_socket()
      raise DaemonError(f'cannot bind daemon socket: {error}') from error

  def _remove_stale_socket(self) -> None:
    '''Refuse a live or foreign path; unlink only a dead daemon socket.'''
    if not (self.socket_path.exists() or self.socket_path.is_symlink()):
      return
    if self.socket_path.is_symlink():
      raise DaemonError(f'refusing to replace socket symlink: {self.socket_path}')
    info = self.socket_path.stat()
    if not stat.S_ISSOCK(info.st_mode):
      raise DaemonError(f'refusing to replace non-socket path: {self.socket_path}')
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
      probe.settimeout(0.5)
      probe.connect(str(self.socket_path))
    except OSError:
      try:
        self.socket_path.unlink()
      except OSError as error:
        raise DaemonError(f'cannot remove stale socket: {error}') from error
    else:
      raise DaemonError(f'daemon already listening on {self.socket_path}')
    finally:
      probe.close()

  def _serve_connection(
    self, connection: socket.socket, credentials: PeerCredentials
  ) -> None:
    connection.settimeout(self.connection_timeout)
    data = bytearray()
    while b'\n' not in data:
      try:
        chunk = connection.recv(65536)
      except TimeoutError:
        self._send(connection, {'ok': False, 'error': 'request timed out'})
        return
      if not chunk:
        return
      data.extend(chunk)
      if len(data) > _MAX_REQUEST_BYTES:
        self._send(connection, {'ok': False, 'error': 'request header too large'})
        return
    line, _, rest = bytes(data).partition(b'\n')
    try:
      request = json.loads(line.decode('utf-8'))
    except ValueError as error:
      self._send(connection, {'ok': False, 'error': f'invalid request: {error}'})
      return
    if not isinstance(request, dict):
      self._send(connection, {'ok': False, 'error': 'request must be a JSON object'})
      return

    body = b''
    if request.get('op') in _UPLOAD_OPERATIONS:
      try:
        size = int(request.get('size', -1))
      except (TypeError, ValueError):
        self._send(connection, {'ok': False, 'error': 'invalid upload size'})
        return
      if size < 0 or size > self.max_upload_bytes:
        self._send(
          connection,
          {
            'ok': False,
            'error': (
              f'upload size must be between 0 and {self.max_upload_bytes} bytes'
            ),
          },
        )
        return
      payload = bytearray(rest[:size])
      while len(payload) < size:
        try:
          chunk = connection.recv(65536)
        except TimeoutError:
          self._send(connection, {'ok': False, 'error': 'upload timed out'})
          return
        if not chunk:
          break
        payload.extend(chunk)
      if len(payload) != size:
        self._send(connection, {'ok': False, 'error': 'truncated upload'})
        return
      body = bytes(payload)

    try:
      value = self._dispatch(request, credentials, body)
    except (OSError, ValueError, SodsError) as error:
      self._send(connection, {'ok': False, 'error': str(error)})
      return
    except Exception as error:
      # Keep the daemon alive even if a request triggers a bug in an operation.
      self._send(connection, {'ok': False, 'error': f'internal daemon error: {error}'})
      return
    if isinstance(value, NarExport):
      self._send(connection, {'ok': True, 'value': nar_export_payload(value)})
      connection.sendall(value.nar)
      return
    self._send(connection, {'ok': True, 'value': value})

  def _send(self, connection: socket.socket, payload: dict[str, object]) -> None:
    connection.sendall(json.dumps(payload).encode('utf-8') + b'\n')

  def _dispatch(
    self,
    request: dict[str, object],
    credentials: PeerCredentials,
    body: bytes,
  ) -> object:
    operation = request.get('op')
    if operation == 'store_dir':
      return self.store.store_dir
    if operation == 'limits':
      return {'max_upload_bytes': self.max_upload_bytes}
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
    if operation == 'add_nar_to_store':
      raw_references = request.get('references')
      references = None if raw_references is None else self._paths(raw_references)
      return str(
        self.store.add_nar_to_store(str(request['name']), body, references=references)
      )
    if operation == 'add_data_to_store':
      return str(
        self.store.add_data_to_store(
          str(request['name']),
          body,
          executable=bool(request.get('executable', False)),
        )
      )
    if operation == 'export_nar':
      path = self._path(request, 'path')
      info = self.store.query_path_info(path)
      if info is None:
        raise DaemonError(f'path is not valid: {path}')
      return NarExport(info, self.store.export_nar(path))
    if operation == 'import_nar':
      path = self._path(request, 'path')
      raw_references = request.get('references')
      if not isinstance(raw_references, list):
        raise ValueError('import_nar needs a references list')
      deriver = request.get('deriver')
      info = self.store.import_nar(
        path,
        body,
        self._paths(raw_references),
        deriver=(
          StorePath.parse(str(deriver), self.store.store_dir) if deriver else None
        ),
      )
      return path_info_payload(info)
    if operation == 'register_paths':
      raise DaemonError(
        'register_paths is not available over the daemon; builds run in the daemon'
      )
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
    if operation == 'build':
      with self._build_lock:
        derivation_path = self._path(request, 'path')
        graph = self._load_graph(derivation_path)
        derivation = graph.get(derivation_path)
        if derivation is None:
          raise DaemonError(f'derivation is not in the graph: {derivation_path}')
        engine = BuildEngine(
          self.store, graph, self.sandbox_factory(), log_dir=self.log_dir
        )
        result = engine.build(derivation, check=bool(request.get('check', False)))
      return build_result_payload(result)
    if operation == 'collect_garbage':
      if not self.peer_policy.is_admin(credentials, os.geteuid()):
        raise DaemonError(
          'permission denied: garbage collection requires an admin peer'
        )
      with self._build_lock:
        roots = self._paths(request.get('roots', []))
        result = self.store.collect_garbage(
          roots, collect_all=bool(request.get('collect_all', False))
        )
      return gc_result_payload(result)
    raise ValueError(f'unknown daemon operation: {operation!r}')

  def _path(self, request: dict[str, object], key: str) -> StorePath:
    return StorePath.parse(str(request[key]), self.store.store_dir)

  def _load_graph(self, path: StorePath) -> DerivationGraph:
    '''Load a derivation and its inputs from the store into a graph.'''
    graph = DerivationGraph(self.store.store_dir)
    seen: set[StorePath] = set()
    visiting: set[StorePath] = set()

    def load(drv_path: StorePath) -> None:
      if drv_path in seen:
        return
      if drv_path in visiting:
        raise DaemonError(f'derivation cycle at {drv_path}')
      visiting.add(drv_path)
      try:
        if not self.store.is_valid_path(drv_path):
          raise DaemonError(f'derivation is not in the store: {drv_path}')
        try:
          data = Path(drv_path.path).read_bytes()
        except OSError as error:
          raise DaemonError(f'cannot read {drv_path}: {error}') from error
        derivation = read_drv(data, self.store.store_dir)
        for input_path in derivation.input_drvs:
          load(input_path)
        expected = graph.add(derivation)
        if expected != drv_path:
          raise DaemonError(f'{drv_path}: content maps to {expected}')
        seen.add(drv_path)
      finally:
        visiting.discard(drv_path)

    load(path)
    return graph

  def _paths(self, values: object) -> tuple[StorePath, ...]:
    if not isinstance(values, list):
      raise ValueError('expected a list of store paths')
    return tuple(StorePath.parse(str(value), self.store.store_dir) for value in values)
