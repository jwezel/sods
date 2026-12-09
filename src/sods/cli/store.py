'''``sods store`` subcommands.'''

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from pathlib import Path

from sods.cli.backend import add_daemon_option, open_store
from sods.core.errors import InvalidStorePath, SodsError
from sods.core.storepath import StorePath
from sods.store import default_db_path, default_store_dir
from sods.store.errors import StoreError
from sods.store.store import PathInfo, Store


def add_store_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``store`` command and its subcommands.'''
  common = argparse.ArgumentParser(add_help=False)
  common.add_argument(
    '--store-dir',
    default=default_store_dir(),
    help='store directory (default: %(default)s)',
  )
  common.add_argument(
    '--db',
    default=str(default_db_path()),
    help='store database; must belong to the store directory (default: %(default)s)',
  )
  add_daemon_option(common)

  store = subparsers.add_parser(
    'store',
    parents=[common],
    help='inspect and modify the store',
  )
  commands = store.add_subparsers(dest='store_command', required=True)

  add = commands.add_parser('add', help='copy a file or directory into the store')
  add.add_argument('paths', nargs='+', metavar='PATH')
  add.add_argument('--name', help='store-path name (default: the source basename)')
  add.add_argument('--flat', action='store_true', help='use a flat file hash')
  add.add_argument(
    '--reference',
    action='append',
    default=[],
    metavar='PATH',
    help='declare a reference instead of scanning',
  )

  add_text = commands.add_parser('add-text', help='add a text file to the store')
  add_text.add_argument('text')
  add_text.add_argument('--name', default='text')
  add_text.add_argument(
    '--reference',
    action='append',
    default=[],
    metavar='PATH',
    help='declare a reference',
  )

  query = commands.add_parser('query', help='show information about a store path')
  query.add_argument('path')
  query.add_argument('--json', action='store_true')
  group = query.add_mutually_exclusive_group()
  group.add_argument('--references', action='store_true')
  group.add_argument('--referrers', action='store_true')
  group.add_argument('--closure', action='store_true')

  paths = commands.add_parser('paths', help='list valid paths')
  paths.add_argument('--json', action='store_true')

  verify = commands.add_parser('verify', help='check paths against their metadata')
  verify.add_argument('--json', action='store_true')

  gc = commands.add_parser(
    'gc', help='delete paths not reachable from roots (or every path with --all)'
  )
  scope = gc.add_mutually_exclusive_group()
  scope.add_argument('--root', action='append', default=[], metavar='PATH')
  scope.add_argument(
    '--all',
    dest='collect_all',
    action='store_true',
    help='delete every valid path; requires an explicit choice',
  )
  gc.add_argument('--json', action='store_true')


def run_store_command(arguments: argparse.Namespace) -> int:
  '''Dispatch a parsed ``store`` command.'''
  try:
    with open_store(arguments) as store:
      if arguments.store_command == 'add':
        return _add(store, arguments)
      if arguments.store_command == 'add-text':
        return _add_text(store, arguments)
      if arguments.store_command == 'query':
        return _query(store, arguments)
      if arguments.store_command == 'paths':
        return _paths(store, arguments)
      if arguments.store_command == 'verify':
        return _verify(store, arguments)
      if arguments.store_command == 'gc':
        return _gc(store, arguments)
  except (StoreError, InvalidStorePath, OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  print('sods: unknown store command', file=sys.stderr)
  return 2


def _references(store: Store, raw: Iterable[str]) -> list[StorePath]:
  return [StorePath.parse(value, store.store_dir) for value in raw]


def _add(store: Store, arguments: argparse.Namespace) -> int:
  if arguments.name is not None and len(arguments.paths) != 1:
    raise StoreError('--name can only be used with a single path')
  declared = _references(store, arguments.reference)
  for raw in arguments.paths:
    source = Path(raw)
    name = arguments.name or source.name
    path = store.add_path_to_store(
      name,
      source,
      recursive=not arguments.flat,
      references=declared if declared else None,
    )
    print(path)
  return 0


def _add_text(store: Store, arguments: argparse.Namespace) -> int:
  declared = _references(store, arguments.reference)
  path = store.add_text_to_store(arguments.name, arguments.text, references=declared)
  print(path)
  return 0


def _path_info(store: Store, path: StorePath) -> PathInfo:
  info = store.query_path_info(path)
  if info is None:
    raise StoreError(f'path is not valid: {path}')
  return info


def _query(store: Store, arguments: argparse.Namespace) -> int:
  path = StorePath.parse(arguments.path, store.store_dir)
  if arguments.references:
    return _print_paths(sorted(store.references(path), key=str), arguments.json)
  if arguments.referrers:
    return _print_paths(sorted(store.referrers(path), key=str), arguments.json)
  if arguments.closure:
    return _print_paths(sorted(store.closure([path]), key=str), arguments.json)

  info = _path_info(store, path)
  if arguments.json:
    print(json.dumps(_info_json(info), indent=2))
    return 0
  print(f'Path: {info.path}')
  print(f'NarHash: {info.nar_hash}')
  print(f'NarSize: {info.nar_size}')
  print(f'Deriver: {info.deriver}')
  print(f"Ultimate: {'yes' if info.ultimate else 'no'}")
  print('References:')
  for reference in sorted(info.references, key=str):
    print(f'  {reference}')
  return 0


def _info_json(info: PathInfo) -> dict[str, object]:
  return {
    'path': str(info.path),
    'nar_hash': str(info.nar_hash),
    'nar_size': info.nar_size,
    'deriver': str(info.deriver) if info.deriver is not None else None,
    'references': sorted(str(reference) for reference in info.references),
    'registration_time': info.registration_time,
    'ultimate': info.ultimate,
  }


def _print_paths(paths: Iterable[StorePath], as_json: bool) -> int:
  rendered = [str(path) for path in paths]
  if as_json:
    print(json.dumps(rendered, indent=2))
  else:
    for value in rendered:
      print(value)
  return 0


def _paths(store: Store, arguments: argparse.Namespace) -> int:
  return _print_paths(sorted(store.query_all_valid_paths(), key=str), arguments.json)


def _verify(store: Store, arguments: argparse.Namespace) -> int:
  issues = store.verify()
  if arguments.json:
    print(
      json.dumps(
        [{'path': str(issue.path), 'message': issue.message} for issue in issues],
        indent=2,
      )
    )
  else:
    for issue in issues:
      print(f'{issue.path}: {issue.message}', file=sys.stderr)
  return 1 if issues else 0


def _gc(store: Store, arguments: argparse.Namespace) -> int:
  roots = [StorePath.parse(value, store.store_dir) for value in arguments.root]
  result = store.collect_garbage(roots, collect_all=arguments.collect_all)
  if arguments.json:
    print(
      json.dumps(
        {
          'removed': [str(path) for path in result.removed],
          'bytes_freed': result.bytes_freed,
        },
        indent=2,
      )
    )
  else:
    for path in result.removed:
      print(path)
    print(f'freed {result.bytes_freed} bytes', file=sys.stderr)
  return 0
