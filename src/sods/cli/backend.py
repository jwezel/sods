'''Select the local store or a daemon client for a command.'''

from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import contextmanager

from sods.daemon.client import DaemonStore
from sods.store.store import LocalStore, Store


def add_daemon_option(parser: argparse.ArgumentParser) -> None:
  '''Register ``--daemon-socket`` on a command parser.'''
  parser.add_argument(
    '--daemon-socket',
    default=None,
    metavar='SOCKET',
    help='use a running daemon instead of opening the store directly',
  )


@contextmanager
def open_store(arguments: argparse.Namespace) -> Iterator[Store]:
  '''Open the daemon when ``--daemon-socket`` is set, else the local store.'''
  socket_path = getattr(arguments, 'daemon_socket', None)
  if socket_path:
    client = DaemonStore(socket_path)
    try:
      yield client
    finally:
      client.close()
    return
  with LocalStore(arguments.store_dir, arguments.db) as store:
    yield store
