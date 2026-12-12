'''``sods system``: build a declarative system configuration.'''

from __future__ import annotations

import argparse
import runpy
import sys
from pathlib import Path

from sods.cli.backend import add_daemon_option, build_derivation, open_store
from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.core.values import Map
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.profile.manifest import Manifest, ManifestEntry
from sods.store.layout import default_db_path, default_state_dir, default_store_dir
from sods.system import OperatingSystem, root_system_path, system_store_path
from sods.system_image import ImageError, build_image


def add_system_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``system`` command.'''
  system = subparsers.add_parser('system', help='build a system configuration')
  commands = system.add_subparsers(dest='system_command', required=True)
  build = commands.add_parser('build', help='build an operating-system value')
  build.add_argument('--store-dir', default=default_store_dir())
  build.add_argument('--db', default=str(default_db_path()))
  add_daemon_option(build)
  build.add_argument(
    '--log-dir',
    default=None,
    help='local build log directory; daemon builds use the daemon log',
  )
  build.add_argument('--state-dir', default=None)
  build.add_argument('--system', default='x86_64-linux')
  build.add_argument('config', metavar='CONFIG.py')

  image = commands.add_parser(
    'image', help='assemble a rootfs, initrd, and bootable ISO'
  )
  image.add_argument('--kernel', required=True, metavar='FILE')
  image.add_argument('--rootfs', required=True, metavar='DIR')
  image.add_argument('--output', required=True, metavar='DIR')
  image.add_argument(
    '--init',
    default=None,
    metavar='FILE',
    help='use this init binary instead of the shell init',
  )
  image.add_argument(
    '--userland',
    action='append',
    default=[],
    metavar='DIR',
    help='install bin/sbin from this package output and its library closure',
  )
  image.add_argument(
    '--os',
    default=None,
    metavar='CONFIG.py',
    help='build this operating-system config and merge its etc',
  )
  image.add_argument('--store-dir', default=default_store_dir())
  image.add_argument('--db', default=str(default_db_path()))
  add_daemon_option(image)
  image.add_argument(
    '--log-dir',
    default=None,
    help='local build log directory; daemon builds use the daemon log',
  )
  image.add_argument('--state-dir', default=None)
  image.add_argument('--system', default='x86_64-linux')
  image.add_argument(
    '--config',
    default=None,
    metavar='DIR',
    help='merge a sods system build tree (its etc) into the rootfs',
  )
  image.add_argument('--no-iso', action='store_true')


def _build_operating_system(
  arguments: argparse.Namespace,
  config_file: Path,
  target_system: str,
) -> tuple[OperatingSystem, StorePath]:
  '''Evaluate and build one operating-system value, returning its store path.'''
  try:
    namespace = runpy.run_path(str(config_file))
  except Exception as error:
    raise SodsError(f'cannot evaluate {config_file}: {error}') from error
  operating_system = namespace.get('OS') or namespace.get('operating_system')
  if not isinstance(operating_system, OperatingSystem):
    raise SodsError('config must define OS = OperatingSystem(...)')
  with open_store(arguments) as store:
    plan = PackagePlan(store, system=target_system)
    engine = BuildEngine(
      store,
      plan.graph,
      BwrapSandbox(),
      log_dir=Path(arguments.log_dir) if arguments.log_dir else None,
    )
    manifest = Manifest()
    for package in operating_system.packages:
      derivation = plan.derivation(package)
      build_derivation(store, plan.graph, derivation, engine)
      outputs = plan.graph.output_paths(derivation)
      manifest = manifest.add(
        ManifestEntry(
          package.name,
          package.version,
          Map((name, str(path)) for name, path in outputs.items()),
        )
      )
    path = system_store_path(store, operating_system, manifest)
    state_dir = (
      Path(arguments.state_dir) if arguments.state_dir else default_state_dir()
    )
    root_system_path(state_dir, operating_system, path)
  return operating_system, path


def run_system_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods system``.'''
  try:
    if arguments.system_command == 'image':
      config = arguments.config
      if arguments.os is not None:
        if config is not None:
          raise SodsError('--os and --config are mutually exclusive')
        _, built = _build_operating_system(
          arguments, Path(arguments.os), arguments.system
        )
        config = built.path
      result = build_image(
        output=arguments.output,
        kernel=arguments.kernel,
        rootfs=arguments.rootfs,
        config=config,
        init=arguments.init,
        userland=arguments.userland,
        make_iso=not arguments.no_iso,
      )
      print(f'rootfs {result.rootfs}')
      print(f'initrd {result.initrd}')
      if result.iso is not None:
        print(f'iso {result.iso}')
      return 0
    _, path = _build_operating_system(
      arguments, Path(arguments.config), arguments.system
    )
    print(path)
    return 0
  except (OSError, SodsError, ImageError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
