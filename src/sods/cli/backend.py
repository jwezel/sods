'''Select the local store or a daemon client for a command.'''

from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import contextmanager

from sods.daemon.client import DaemonStore
from sods.daemon.errors import DaemonError
from sods.store.layout import default_db_path, default_store_dir
from sods.store.store import LocalStore, Store


def add_daemon_option(parser: argparse.ArgumentParser) -> None:
  '''Register ``--daemon-socket`` on a command parser.'''
  parser.add_argument(
    '--daemon-socket',
    default=None,
    metavar='SOCKET',
    help=(
      'use a running daemon instead of opening the store directly; '
      '--db must be omitted and --store-dir must match the daemon'
    ),
  )


def _check_daemon_options(arguments: argparse.Namespace, daemon_store_dir: str) -> None:
  store_dir = getattr(arguments, 'store_dir', None)
  if (
    store_dir is not None
    and str(store_dir) != default_store_dir()
    and str(store_dir) != daemon_store_dir
  ):
    raise DaemonError(
      f'--store-dir {store_dir} does not match the daemon store ' f'{daemon_store_dir}'
    )
  db_path = getattr(arguments, 'db', None)
  if db_path is not None and str(db_path) != str(default_db_path()):
    raise DaemonError(
      '--db cannot be combined with --daemon-socket; the daemon owns its database'
    )


@contextmanager
def open_store(arguments: argparse.Namespace) -> Iterator[Store]:
  '''Open the daemon when ``--daemon-socket`` is set, else the local store.'''
  socket_path = getattr(arguments, 'daemon_socket', None)
  if socket_path is not None:
    if not isinstance(socket_path, str) or not socket_path:
      raise DaemonError('--daemon-socket requires a socket path')
    client = DaemonStore(socket_path)
    try:
      _check_daemon_options(arguments, client.store_dir)
      yield client
    finally:
      client.close()
    return
  with LocalStore(arguments.store_dir, arguments.db) as store:
    yield store
