'''``sods copy``: copy store paths from a daemon into a local store.'''

from __future__ import annotations

import argparse
import shlex
import sys

from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.daemon.client import DaemonStore
from sods.daemon.command import CommandStore
from sods.daemon.copy import copy_paths
from sods.store.layout import default_db_path, default_store_dir
from sods.store.store import LocalStore


def add_copy_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``copy`` command.'''
  copy = subparsers.add_parser(
    'copy', help='copy store paths from a daemon into the local store'
  )
  source = copy.add_mutually_exclusive_group(required=True)
  source.add_argument(
    '--from-socket',
    default=None,
    metavar='SOCKET',
    help='daemon socket to copy from',
  )
  source.add_argument(
    '--from-command',
    default=None,
    metavar='CMD',
    help='stdio builder command, e.g. "ssh host sods builder --stdio"',
  )
  copy.add_argument('--store-dir', default=default_store_dir())
  copy.add_argument('--db', default=str(default_db_path()))
  copy.add_argument('paths', nargs='+', metavar='PATH')


def run_copy_command(arguments: argparse.Namespace) -> int:
  '''Copy the closure of each path, dependencies first.'''
  try:
    source_context = (
      CommandStore(shlex.split(arguments.from_command))
      if arguments.from_command
      else DaemonStore(arguments.from_socket)
    )
    with source_context as source:
      with LocalStore(arguments.store_dir, arguments.db) as target:
        roots = [StorePath.parse(path, source.store_dir) for path in arguments.paths]
        for path in copy_paths(source, target, roots):
          print(path)
    return 0
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
