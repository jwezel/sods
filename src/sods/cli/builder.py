'''``sods builder``: serve the store protocol over stdin/stdout for SSH.'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sods.core.errors import SodsError
from sods.daemon.server import DaemonServer
from sods.store.layout import default_db_path, default_store_dir
from sods.store.store import LocalStore


def add_builder_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``builder`` command.'''
  builder = subparsers.add_parser(
    'builder', help='serve the store protocol on stdin/stdout for SSH'
  )
  builder.add_argument('--stdio', action='store_true')
  builder.add_argument('--store-dir', default=default_store_dir())
  builder.add_argument('--db', default=str(default_db_path()))
  builder.add_argument('--log-dir', default=None)


def run_builder_command(arguments: argparse.Namespace) -> int:
  '''Serve build/store requests on stdio until the client closes it.'''
  if not arguments.stdio:
    print('sods: builder only supports --stdio', file=sys.stderr)
    return 2
  try:
    with LocalStore(arguments.store_dir, arguments.db) as store:
      server = DaemonServer(
        store,
        Path('/nonexistent'),
        log_dir=Path(arguments.log_dir) if arguments.log_dir else None,
      )
      server.serve_stream(sys.stdin.buffer, sys.stdout.buffer)
    return 0
  except (OSError, SodsError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
