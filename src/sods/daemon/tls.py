'''Optional authenticated TLS listener for the daemon protocol.'''

from __future__ import annotations

import hmac
import os
import socket
import ssl
import threading
from pathlib import Path

from sods.daemon.errors import DaemonError
from sods.daemon.peer import PeerCredentials
from sods.daemon.server import DaemonServer

_AUTH_LIMIT = 4096


class TlsDaemonServer:
  '''Serve the JSON protocol over TLS with a pre-shared token.

  The Unix socket remains the primary transport.  This listener is opt-in and
  authenticates each connection with an ``AUTH <token>`` line before the first
  JSON frame.  Authenticated clients act as the daemon's own user, so the
  daemon owner controls which accounts may hold the token.
  '''

  def __init__(
    self,
    daemon: DaemonServer,
    host: str,
    port: int,
    certificate: Path,
    key: Path,
    token: str,
    *,
    connection_timeout: float = 5.0,
  ) -> None:
    if not token:
      raise DaemonError('the TLS listener needs a token')
    self.daemon = daemon
    self.host = host
    self.port = port
    self.connection_timeout = connection_timeout
    self._token = token.encode('utf-8')
    self._context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    try:
      self._context.load_cert_chain(certificate, key)
    except (OSError, ssl.SSLError) as error:
      raise DaemonError(f'cannot load TLS certificate: {error}') from error
    self._socket: socket.socket | None = None
    self._stop = threading.Event()

  def bind(self) -> None:
    '''Bind the TCP listener without serving.'''
    if self._socket is not None:
      return
    family = socket.AF_INET6 if ':' in self.host else socket.AF_INET
    listener = socket.socket(family, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
      listener.bind((self.host, self.port))
      listener.listen(16)
    except OSError:
      listener.close()
      raise
    self._socket = listener
    self.port = listener.getsockname()[1]

  def serve_forever(self) -> None:
    '''Accept and authenticate TLS clients until ``shutdown``.'''
    if self._socket is None:
      self.bind()
    assert self._socket is not None
    while not self._stop.is_set():
      try:
        client, _ = self._socket.accept()
      except OSError:
        break
      try:
        connection = self._context.wrap_socket(client, server_side=True)
      except (OSError, ssl.SSLError):
        client.close()
        continue
      try:
        connection.settimeout(self.connection_timeout)
        token = self._authenticate(connection)
      except (OSError, ssl.SSLError):
        connection.close()
        continue
      if token is None:
        connection.close()
        continue
      credentials = PeerCredentials(
        pid=os.getpid(),
        uid=os.geteuid(),
        gid=os.getegid(),
        groups=frozenset(os.getgroups()) | {os.getegid()},
      )
      if not self.daemon.peer_policy.allows(credentials, os.geteuid()):
        try:
          connection.sendall(b'ERR permission denied\n')
        except OSError:
          pass
        connection.close()
        continue
      threading.Thread(
        target=self.daemon.serve_authenticated,
        args=(connection, credentials),
        name='sods-tls-connection',
        daemon=True,
      ).start()

  def _authenticate(self, connection: ssl.SSLSocket) -> bytes | None:
    data = bytearray()
    while b'\n' not in data:
      chunk = connection.recv(4096)
      if not chunk:
        return None
      data.extend(chunk)
      if len(data) > _AUTH_LIMIT:
        return None
    line = bytes(data).partition(b'\n')[0].strip()
    if not line.startswith(b'AUTH '):
      connection.sendall(b'ERR authentication required\n')
      return None
    supplied = line[5:].strip()
    if not hmac.compare_digest(supplied, self._token):
      connection.sendall(b'ERR authentication failed\n')
      return None
    connection.sendall(b'OK\n')
    return supplied

  def shutdown(self) -> None:
    '''Stop accepting connections and close the listener.'''
    self._stop.set()
    if self._socket is not None:
      try:
        self._socket.close()
      finally:
        self._socket = None
