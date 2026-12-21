'''Package-manager commands: profiles, generations, GC, and inspection.'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sods.cli.backend import add_daemon_option, build_derivation, open_store
from sods.config import resolve_substituters
from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.core.values import Map
from sods.drv.derivation import Derivation
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import BASE_SETS, Package, package_by_name
from sods.profile.errors import ProfileError
from sods.profile.manifest import Manifest, ManifestEntry
from sods.profile.profile import ProfileManager, create_generation
from sods.store.layout import default_db_path, default_store_dir
from sods.store.store import Store
from sods.subst.cache import Substituter
from sods.subst.errors import SignatureError, SubstituteError
from sods.subst.narinfo import public_keys


def _add_store_options(parser: argparse.ArgumentParser) -> None:
  parser.add_argument('--store-dir', default=default_store_dir())
  parser.add_argument('--db', default=str(default_db_path()))
  add_daemon_option(parser)
  parser.add_argument('--state-dir', default=None)
  parser.add_argument('--profile', default='default')
  parser.add_argument('--system', default='x86_64-linux')
  parser.add_argument(
    '--log-dir',
    default=None,
    help='local build log directory; daemon builds use the daemon log',
  )


def _add_substitute_options(parser: argparse.ArgumentParser) -> None:
  parser.add_argument(
    '--substitute-url',
    '--substitute-urls',
    action='append',
    default=[],
    dest='substitute_url',
    metavar='URL',
  )
  parser.add_argument('--public-key', action='append', default=[])
  parser.add_argument('--allow-unsigned', action='store_true')
  parser.add_argument(
    '--no-substitute',
    action='store_true',
    help='disable configured and default substitute repositories',
  )


def add_manage_parsers(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the package-manager commands.'''
  install = subparsers.add_parser('install', help='install packages into a profile')
  _add_store_options(install)
  _add_substitute_options(install)
  install.add_argument('names', nargs='+', metavar='PACKAGE')

  remove = subparsers.add_parser('remove', help='remove packages from a profile')
  _add_store_options(remove)
  remove.add_argument('names', nargs='+', metavar='PACKAGE')

  upgrade = subparsers.add_parser('upgrade', help='upgrade the current profile')
  _add_store_options(upgrade)
  _add_substitute_options(upgrade)

  list_generations = subparsers.add_parser(
    'list-generations', help='list profile generations'
  )
  _add_store_options(list_generations)

  rollback = subparsers.add_parser(
    'roll-back', help='switch to the previous generation'
  )
  _add_store_options(rollback)

  delete_generations = subparsers.add_parser(
    'delete-generations', help='delete selected profile generations'
  )
  _add_store_options(delete_generations)
  delete_generations.add_argument(
    'generations', nargs='*', type=int, metavar='N', help='generation numbers'
  )
  delete_generations.add_argument(
    '--keep',
    type=int,
    default=None,
    metavar='N',
    help='keep the current generation plus the N most recent others',
  )

  gc = subparsers.add_parser('gc', help='collect unreachable store paths')
  _add_store_options(gc)
  gc.add_argument('--all', dest='collect_all', action='store_true')

  size = subparsers.add_parser('size', help='show the closure size of store paths')
  _add_store_options(size)
  size.add_argument('paths', nargs='+', metavar='PATH')

  graph = subparsers.add_parser('graph', help='print the closure graph as DOT')
  _add_store_options(graph)
  graph.add_argument('path', metavar='PATH')

  describe = subparsers.add_parser('describe', help='show package metadata')
  describe.add_argument('name', metavar='PACKAGE')

  substitute = subparsers.add_parser(
    'substitute', help='fetch a store path from a cache'
  )
  _add_store_options(substitute)
  substitute.add_argument('path', metavar='PATH')
  substitute.add_argument('--url', action='append', default=[])
  substitute.add_argument('--public-key', action='append', default=[])
  substitute.add_argument('--allow-unsigned', action='store_true')


def _profile_manager(
  arguments: argparse.Namespace, store_dir: str | None = None
) -> ProfileManager:
  return ProfileManager(
    arguments.profile,
    state_dir=Path(arguments.state_dir) if arguments.state_dir else None,
    store_dir=store_dir if store_dir is not None else arguments.store_dir,
  )


def _manager(arguments: argparse.Namespace, store: Store) -> ProfileManager:
  return _profile_manager(arguments, store.store_dir)


def _engine(
  store: Store, plan: PackagePlan, arguments: argparse.Namespace
) -> BuildEngine:
  return BuildEngine(
    store,
    plan.graph,
    BwrapSandbox(),
    log_dir=Path(arguments.log_dir) if arguments.log_dir else None,
  )


def _entry(
  package: Package, outputs: Map[str, StorePath], name: str | None = None
) -> ManifestEntry:
  return ManifestEntry(
    name or package.name,
    package.version,
    Map((output, str(path)) for output, path in outputs.items()),
  )


def _registry_entries(name: str) -> tuple[tuple[str, Package], ...]:
  '''Return registry names and packages for a name or base-set group.'''
  group = BASE_SETS.get(name)
  if group is not None:
    return group
  return ((name, package_by_name(name)),)


def _group_names(name: str) -> tuple[str, ...] | None:
  group = BASE_SETS.get(name)
  if group is None:
    return None
  return tuple(registry_name for registry_name, _package in group)


def _substituter(store: Store, arguments: argparse.Namespace) -> Substituter | None:
  if getattr(arguments, 'no_substitute', False):
    return None
  urls, keys = resolve_substituters(
    arguments.substitute_url,
    arguments.public_key,
    allow_unsigned=arguments.allow_unsigned,
  )
  if not urls:
    return None
  return Substituter(
    store,
    urls,
    keys=public_keys(keys),
    allow_unsigned=arguments.allow_unsigned,
  )


def _try_substitute(
  store: Store,
  plan: PackagePlan,
  derivation: Derivation,
  substituter: Substituter | None,
) -> None:
  if substituter is None:
    return
  for path in plan.graph.output_paths(derivation).values():
    if store.is_valid_path(path):
      continue
    try:
      substituter.fetch(path)
    except SignatureError:
      raise
    except SubstituteError:
      continue


def _install(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    manager = _manager(arguments, store)
    manifest = manager.current_manifest()
    plan = PackagePlan(store, system=arguments.system, fetch_origins=False)
    engine = _engine(store, plan, arguments)
    substituter = _substituter(store, arguments)
    for name in arguments.names:
      for registry_name, package in _registry_entries(name):
        derivation = plan.derivation(package)
        _try_substitute(store, plan, derivation, substituter)
        outputs = plan.graph.output_paths(derivation)
        if not all(store.is_valid_path(path) for path in outputs.values()):
          plan.materialize_origins(package)
          build_derivation(store, plan.graph, derivation, engine)
        manifest = manifest.add(_entry(package, outputs, registry_name))
    generation = create_generation(manager, store, manifest)
    print(f'generation {generation[0]} {generation[2]}')
    return 0


def _remove(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    manager = _manager(arguments, store)
    manifest = manager.current_manifest()
    for name in arguments.names:
      group = _group_names(name)
      if group is None:
        manifest = manifest.remove(name)
      else:
        for registry_name in group:
          manifest = manifest.remove(registry_name)
    generation = create_generation(manager, store, manifest)
    print(f'generation {generation[0]} {generation[2]}')
    return 0


def _upgrade(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    manager = _manager(arguments, store)
    manifest = manager.current_manifest()
    plan = PackagePlan(store, system=arguments.system, fetch_origins=False)
    engine = _engine(store, plan, arguments)
    substituter = _substituter(store, arguments)
    for entry in manifest.entries:
      package = package_by_name(entry.name)
      derivation = plan.derivation(package)
      _try_substitute(store, plan, derivation, substituter)
      outputs = plan.graph.output_paths(derivation)
      if not all(store.is_valid_path(path) for path in outputs.values()):
        plan.materialize_origins(package)
        build_derivation(store, plan.graph, derivation, engine)
      manifest = manifest.add(_entry(package, outputs))
    generation = create_generation(manager, store, manifest)
    print(f'generation {generation[0]} {generation[2]}')
    return 0


def _list_generations(arguments: argparse.Namespace) -> int:
  manager = _profile_manager(arguments)
  current = manager.current()
  for number, _link, store_path in manager.generations():
    marker = '*' if current is not None and current[0] == number else ' '
    print(f'{marker} {number} {store_path}')
  return 0


def _rollback(arguments: argparse.Namespace) -> int:
  manager = _profile_manager(arguments)
  generation = manager.rollback()
  print(f'generation {generation[0]} {generation[2]}')
  return 0


def _delete_generations(arguments: argparse.Namespace) -> int:
  manager = _profile_manager(arguments)
  if arguments.keep is not None:
    if arguments.generations:
      raise ProfileError('--keep cannot be combined with generation numbers')
    if arguments.keep < 1:
      raise ProfileError('--keep must be at least 1')
    generations = manager.generations()
    keep = {number for number, _, _ in generations[-arguments.keep :]}
    current = manager.current()
    if current is not None:
      keep.add(current[0])
    numbers = [number for number, _, _ in generations if number not in keep]
  else:
    numbers = arguments.generations
  deleted = manager.delete_generations(numbers)
  for number, _link, path in deleted:
    print(f'deleted generation {number} {path}')
  return 0


def _gc(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    manager = _manager(arguments, store)
    if arguments.collect_all:
      manager.remove_all_generations()
    result = store.collect_garbage(
      manager.gc_roots(), collect_all=arguments.collect_all
    )
    for path in result.removed:
      print(path)
    print(f'freed {result.bytes_freed} bytes', file=sys.stderr)
    return 0


def _size(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    roots = [StorePath.parse(path, store.store_dir) for path in arguments.paths]
    total = 0
    for path in store.closure(roots):
      info = store.query_path_info(path)
      if info is not None:
        total += info.nar_size
    print(total)
    return 0


def _graph(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    root = StorePath.parse(arguments.path, store.store_dir)
    closure = sorted(store.closure([root]), key=str)
    print('digraph sods {')
    for path in closure:
      print(f'  "{path}";')
    for path in closure:
      for reference in sorted(store.references(path), key=str):
        print(f'  "{path}" -> "{reference}";')
    print('}')
    return 0


def _describe(arguments: argparse.Namespace) -> int:
  group = BASE_SETS.get(arguments.name)
  if group is not None:
    print(f'Base set: {arguments.name}')
    for registry_name, package in group:
      print(f'  {registry_name} {package.version}')
    return 0
  package = package_by_name(arguments.name)
  print(f'Name: {package.name}')
  print(f'Version: {package.version}')
  print(f'Build system: {package.build_system.name}')
  print(f'Outputs: {", ".join(package.outputs)}')
  print(f'Synopsis: {package.synopsis}')
  print(f'Home page: {package.home_page}')
  print(f'License: {package.license}')
  if package.source is not None:
    print(f'Source: {package.source.name} {package.source.sha256.base32()}')
  return 0


def _substitute(arguments: argparse.Namespace) -> int:
  with open_store(arguments) as store:
    path = StorePath.parse(arguments.path, store.store_dir)
    urls, keys = resolve_substituters(
      arguments.url,
      arguments.public_key,
      allow_unsigned=arguments.allow_unsigned,
    )
    if not urls:
      raise SodsError('no substitute URL configured')
    substituter = Substituter(
      store,
      urls,
      keys=public_keys(keys),
      allow_unsigned=arguments.allow_unsigned,
    )
    info = substituter.fetch(path)
    print(info.path)
    return 0


def run_manage_command(arguments: argparse.Namespace) -> int:
  '''Dispatch a package-manager command.'''
  handlers = {
    'install': _install,
    'remove': _remove,
    'upgrade': _upgrade,
    'list-generations': _list_generations,
    'roll-back': _rollback,
    'delete-generations': _delete_generations,
    'gc': _gc,
    'size': _size,
    'graph': _graph,
    'describe': _describe,
    'substitute': _substitute,
  }
  try:
    return handlers[arguments.command](arguments)
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
