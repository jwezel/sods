'''``sods daemon``: serve the store over a Unix socket.'''

from __future__ import annotations

import argparse
import grp
import itertools
import os
import sys
import threading
from pathlib import Path

from sods.core.errors import SodsError
from sods.daemon.peer import PeerPolicy
from sods.daemon.server import DaemonServer
from sods.daemon.tls import TlsDaemonServer
from sods.engine.sandbox import BwrapSandbox, BuildUser
from sods.store.layout import (
  default_db_path,
  default_socket_path,
  default_store_dir,
)
from sods.store.store import LocalStore


def _gid(value: str) -> int:
  if value.isdigit():
    return int(value)
  try:
    return grp.getgrnam(value).gr_gid
  except KeyError as error:
    raise SodsError(f'unknown group: {value}') from error


def _mode(value: str) -> int:
  try:
    mode = int(value, 8)
  except ValueError as error:
    raise SodsError(f'invalid socket mode: {value!r}') from error
  if not 0 <= mode <= 0o777:
    raise SodsError(f'invalid socket mode: {value!r}')
  return mode


def _endpoint(value: str) -> tuple[str, int]:
  host, separator, port = value.rpartition(':')
  if not separator or not host or not port.isdigit():
    raise SodsError(f'invalid TCP endpoint: {value!r}')
  return host.strip('[]'), int(port)


def add_daemon_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``daemon`` command.'''
  daemon = subparsers.add_parser('daemon', help='serve the store over a Unix socket')
  daemon.add_argument('--store-dir', default=default_store_dir())
  daemon.add_argument('--db', default=str(default_db_path()))
  daemon.add_argument('--socket', default=str(default_socket_path()))
  daemon.add_argument('--socket-group', default=None, metavar='GROUP')
  daemon.add_argument(
    '--socket-mode', default=None, metavar='MODE', help='octal, e.g. 0660'
  )
  daemon.add_argument('--allow-uid', action='append', type=int, default=[])
  daemon.add_argument(
    '--allow-group',
    action='append',
    default=[],
    metavar='GROUP',
    help='allow clients whose primary or supplementary group is GROUP',
  )
  daemon.add_argument(
    '--admin-uid',
    action='append',
    type=int,
    default=[],
    help='allow a UID to run garbage collection and other admin operations',
  )
  daemon.add_argument(
    '--admin-group',
    action='append',
    default=[],
    metavar='GROUP',
    help='allow a group to run garbage collection',
  )
  daemon.add_argument('--no-same-user', action='store_true')
  daemon.add_argument(
    '--build-user',
    action='append',
    default=[],
    metavar='NAME:UID:GID',
    help='run builds as this unprivileged user (root daemon only)',
  )
  daemon.add_argument('--log-dir', default=None)
  daemon.add_argument(
    '--max-upload-bytes',
    type=int,
    default=256 * 1024 * 1024,
    metavar='BYTES',
    help='maximum NAR or flat-file upload size',
  )
  daemon.add_argument('--max-connections', type=int, default=32)
  daemon.add_argument(
    '--tcp-listen',
    default=None,
    metavar='HOST:PORT',
    help='also serve the JSON protocol over TLS on this address',
  )
  daemon.add_argument('--tls-cert', default=None, metavar='FILE')
  daemon.add_argument('--tls-key', default=None, metavar='FILE')
  daemon.add_argument('--tls-token-file', default=None, metavar='FILE')


def run_daemon_command(arguments: argparse.Namespace) -> int:
  '''Run the daemon until interrupted.'''
  try:
    os.umask(0o022)
    users = [BuildUser.parse(spec) for spec in arguments.build_user]
    if users and os.geteuid() != 0:
      raise SodsError('--build-user requires a root daemon')
    selected = itertools.cycle(users) if users else None

    def sandbox() -> BwrapSandbox:
      if selected is None:
        return BwrapSandbox()
      return BwrapSandbox(build_user=next(selected))

    policy = PeerPolicy(
      allow_same_user=not arguments.no_same_user,
      allowed_uids=frozenset(arguments.allow_uid),
      allowed_gids=frozenset(_gid(group) for group in arguments.allow_group),
      admin_uids=frozenset(arguments.admin_uid),
      admin_gids=frozenset(_gid(group) for group in arguments.admin_group),
    )
    socket_group = (
      _gid(arguments.socket_group) if arguments.socket_group is not None else None
    )
    socket_mode = (
      _mode(arguments.socket_mode) if arguments.socket_mode is not None else None
    )
    if arguments.max_upload_bytes <= 0:
      raise SodsError('--max-upload-bytes must be positive')
    if arguments.max_connections <= 0:
      raise SodsError('--max-connections must be positive')
    with LocalStore(arguments.store_dir, arguments.db, cross_thread=True) as store:
      server = DaemonServer(
        store,
        Path(arguments.socket),
        peer_policy=policy,
        socket_group=socket_group,
        socket_mode=socket_mode,
        sandbox_factory=sandbox,
        log_dir=Path(arguments.log_dir) if arguments.log_dir else None,
        max_upload_bytes=arguments.max_upload_bytes,
        max_connections=arguments.max_connections,
      )
      server.bind()
      tls_server: TlsDaemonServer | None = None
      if arguments.tcp_listen is not None:
        if (
          arguments.tls_cert is None
          or arguments.tls_key is None
          or arguments.tls_token_file is None
        ):
          raise SodsError(
            '--tcp-listen needs --tls-cert, --tls-key, and --tls-token-file'
          )
        token = Path(arguments.tls_token_file).read_text(encoding='utf-8').strip()
        host, port = _endpoint(arguments.tcp_listen)
        tls_server = TlsDaemonServer(
          server,
          host,
          port,
          Path(arguments.tls_cert),
          Path(arguments.tls_key),
          token,
        )
        tls_server.bind()
        threading.Thread(
          target=tls_server.serve_forever,
          name='sods-tls',
          daemon=True,
        ).start()
        print(
          f'listening on tls://{host}:{tls_server.port}',
          flush=True,
        )
      print(f'listening on {arguments.socket}', flush=True)
      try:
        server.serve_forever()
      except KeyboardInterrupt:
        pass
      finally:
        if tls_server is not None:
          tls_server.shutdown()
        server.shutdown()
  except (OSError, SodsError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  return 0
