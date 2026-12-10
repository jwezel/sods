'''``sods bootstrap``: fetch and verify the pinned Guix bootstrap seed.'''

from __future__ import annotations

import argparse
import sys
import tarfile
import urllib.request
from pathlib import Path

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.guix import (
  BootstrapSource,
  bootstrap_source,
  bootstrap_sources,
)
from sods.bootstrap.manifest import (
  BootstrapSeed,
  verify_seed,
  write_seed,
)
from sods.cli.backend import open_store
from sods.core.errors import SodsError
from sods.core.hashing import Hash, sha256
from sods.lang.plan import ensure_origin
from sods.store.layout import default_db_path, default_store_dir
from sods.store.nar import dump_path
from sods.store.store import Store


def _add_store_options(parser: argparse.ArgumentParser) -> None:
  parser.add_argument('--store-dir', default=default_store_dir())
  parser.add_argument('--db', default=str(default_db_path()))


def add_bootstrap_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``bootstrap`` command and its subcommands.'''
  bootstrap = subparsers.add_parser(
    'bootstrap', help='fetch and verify the Guix bootstrap seed'
  )
  commands = bootstrap.add_subparsers(dest='bootstrap_command', required=True)

  commands.add_parser('list', help='list the pinned bootstrap tarballs')

  fetch = commands.add_parser('fetch', help='fetch pinned tarballs into the store')
  _add_store_options(fetch)
  fetch.add_argument('names', nargs='*', metavar='NAME')

  seed = commands.add_parser(
    'seed', help='write a seed directory, downloading the tarballs'
  )
  seed.add_argument('--output', required=True, metavar='DIR')
  seed.add_argument(
    '--no-download',
    action='store_true',
    help='write seed.json only; do not download the tarballs',
  )
  seed.add_argument('names', nargs='*', metavar='NAME')

  verify = commands.add_parser(
    'verify', help='verify a seed directory or the store copies'
  )
  _add_store_options(verify)
  verify.add_argument('--seed', default=None, metavar='DIR')
  verify.add_argument('names', nargs='*', metavar='NAME')

  unpack = commands.add_parser('unpack', help='extract one pinned tarball')
  _add_store_options(unpack)
  unpack.add_argument('--name', required=True, metavar='NAME')
  unpack.add_argument(
    '--source',
    default=None,
    metavar='FILE',
    help='extract this file instead of the store copy',
  )
  unpack.add_argument('--output', required=True, metavar='DIR')


def run_bootstrap_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods bootstrap``.'''
  try:
    if arguments.bootstrap_command == 'list':
      return _list()
    if arguments.bootstrap_command == 'fetch':
      return _fetch(arguments)
    if arguments.bootstrap_command == 'seed':
      return _seed(arguments)
    if arguments.bootstrap_command == 'verify':
      return _verify(arguments)
    if arguments.bootstrap_command == 'unpack':
      return _unpack(arguments)
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  print('sods: unknown bootstrap command', file=sys.stderr)
  return 2


def _select(names: list[str]) -> tuple[BootstrapSource, ...]:
  if not names:
    return bootstrap_sources()
  selected: list[BootstrapSource] = []
  seen: set[str] = set()
  for name in names:
    source = bootstrap_source(name)
    if source.name not in seen:
      seen.add(source.name)
      selected.append(source)
  return tuple(selected)


def _source_hash(source: BootstrapSource, path: Path) -> Hash:
  if source.kind == 'executable':
    path.chmod(0o755)
    return sha256(dump_path(path))
  return sha256(path.read_bytes())


def _list() -> int:
  for source in bootstrap_sources():
    print(f'{source.name} {source.version} {source.sha256} {source.urls()[0]}')
  return 0


def _fetch(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    for source in _select(arguments.names):
      path = ensure_origin(store, source.origin())
      print(f'{source.name} {path.path}')
  return 0


def _fetch_file(source: BootstrapSource, destination: Path) -> None:
  destination.parent.mkdir(parents=True, exist_ok=True)
  failures: list[str] = []
  for url in source.urls():
    try:
      with urllib.request.urlopen(url, timeout=300) as response:
        destination.write_bytes(response.read())
      break
    except (OSError, ValueError) as error:
      failures.append(f'{url}: {error}')
  else:
    raise BootstrapError(
      f'{source.name}: cannot fetch any mirror: ' + '; '.join(failures)
    )
  if source.kind == 'executable':
    destination.chmod(0o755)
  actual = _source_hash(source, destination)
  if actual != source.hash():
    raise BootstrapError(
      f'{source.name}: hash mismatch: got {actual.base32()}, '
      f'expected {source.sha256}'
    )


def _seed(arguments: argparse.Namespace) -> int:
  directory = Path(arguments.output)
  sources = _select(arguments.names)
  seed = BootstrapSeed.from_sources(sources)
  manifest = write_seed(directory, seed)
  print(f'manifest {manifest}')
  if arguments.no_download:
    return 0
  for source in sources:
    destination = directory / source.filename
    if destination.is_file():
      actual = _source_hash(source, destination)
      if actual == source.hash():
        print(f'{source.name} {destination}')
        continue
    _fetch_file(source, destination)
    print(f'{source.name} {destination}')
  return 0


def _verify_store(store: Store, source: BootstrapSource) -> str:
  origin = source.origin()
  path = origin.store_path(store.store_dir)
  if not store.is_valid_path(path):
    raise BootstrapError(f'{source.name}: not in the store: {path.path}')
  target = Path(path.path)
  actual = _source_hash(source, target)
  if actual != origin.sha256:
    raise BootstrapError(f'{source.name}: store hash mismatch: got {actual.base32()}')
  return path.path


def _verify(arguments: argparse.Namespace) -> int:
  if arguments.seed is not None:
    names = verify_seed(Path(arguments.seed))
    print(f'verified {len(names)} seed entry(ies)')
    return 0
  with open_store(arguments) as store:
    for source in _select(arguments.names):
      print(f'{source.name} {_verify_store(store, source)}')
  return 0


def _unpack(arguments: argparse.Namespace) -> int:
  output = Path(arguments.output)
  output.mkdir(parents=True, exist_ok=True)
  if arguments.source is not None:
    archive_path = Path(arguments.source)
  else:
    with open_store(arguments) as store:
      source = bootstrap_source(arguments.name)
      archive_path = Path(ensure_origin(store, source.origin()).path)
  try:
    with tarfile.open(archive_path, 'r:*') as archive:
      archive.extractall(output, filter='data')
  except (OSError, tarfile.TarError) as error:
    raise BootstrapError(f'cannot unpack {archive_path}: {error}') from error
  print(f'{arguments.name} {output}')
  return 0
