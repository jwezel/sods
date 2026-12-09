'''Select the local store or a daemon client for a command.'''

from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import contextmanager

from sods.daemon.client import DaemonStore
from sods.daemon.errors import DaemonError
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine, BuildResult, write_derivation_graph
from sods.store.layout import (
  default_db_path,
  default_socket_path,
  default_store_dir,
)
from sods.store.store import LocalStore, Store


def add_daemon_option(parser: argparse.ArgumentParser) -> None:
  '''Register ``--daemon`` and ``--daemon-socket`` on a command parser.'''
  parser.add_argument(
    '--daemon',
    action='store_true',
    help='use the daemon at the default socket path',
  )
  parser.add_argument(
    '--daemon-socket',
    default=None,
    metavar='SOCKET',
    help=(
      'use a running daemon instead of opening the store directly; '
      '--db must be omitted and --store-dir must match the daemon'
    ),
  )


def _daemon_socket(arguments: argparse.Namespace) -> str | None:
  explicit = getattr(arguments, 'daemon_socket', None)
  use_default = bool(getattr(arguments, 'daemon', False))
  if explicit is not None and use_default:
    raise DaemonError('--daemon and --daemon-socket are mutually exclusive')
  if explicit is not None:
    if not isinstance(explicit, str) or not explicit:
      raise DaemonError('--daemon-socket requires a socket path')
    return explicit
  if use_default:
    return str(default_socket_path())
  return None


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
  '''Open the requested daemon, else the local store.'''
  socket_path = _daemon_socket(arguments)
  if socket_path is not None:
    client = DaemonStore(socket_path)
    try:
      _check_daemon_options(arguments, client.store_dir)
      yield client
    finally:
      client.close()
    return
  with LocalStore(arguments.store_dir, arguments.db) as store:
    yield store


def build_derivation(
  store: Store,
  graph: DerivationGraph,
  derivation: Derivation,
  engine: BuildEngine,
  *,
  check: bool = False,
) -> BuildResult:
  '''Build locally, or register the graph and ask the daemon to build it.'''
  if isinstance(store, DaemonStore):
    drv_path = write_derivation_graph(store, graph, derivation)
    return store.build(drv_path, check=check)
  return engine.build(derivation, check=check)
