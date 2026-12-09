'''``sods daemon``: serve the store over a Unix socket.'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sods.core.errors import SodsError
from sods.daemon.server import DaemonServer
from sods.store.layout import default_db_path, default_state_dir, default_store_dir
from sods.store.store import LocalStore


def default_socket_path() -> Path:
  '''Return the single-user daemon socket path.'''
  return default_state_dir() / 'daemon-socket' / 'socket'


def add_daemon_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``daemon`` command.'''
  daemon = subparsers.add_parser('daemon', help='serve the store over a Unix socket')
  daemon.add_argument('--store-dir', default=default_store_dir())
  daemon.add_argument('--db', default=str(default_db_path()))
  daemon.add_argument('--socket', default=str(default_socket_path()))


def run_daemon_command(arguments: argparse.Namespace) -> int:
  '''Run the daemon until interrupted.'''
  try:
    with LocalStore(arguments.store_dir, arguments.db) as store:
      server = DaemonServer(store, Path(arguments.socket))
      server.bind()
      print(f'listening on {arguments.socket}', flush=True)
      try:
        server.serve_forever()
      except KeyboardInterrupt:
        pass
      finally:
        server.shutdown()
  except (OSError, SodsError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  return 0
