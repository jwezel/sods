'''``sods build``: build a derivation file.'''

from __future__ import annotations

import argparse
import shlex
import sys
from pathlib import Path

from sods.cli.backend import add_daemon_option, build_derivation, open_store
from sods.core.errors import InvalidStorePath, SodsError
from sods.core.storepath import StorePath
from sods.daemon.command import CommandStore
from sods.drv.canonical import read_drv
from sods.drv.derivation import Derivation
from sods.drv.errors import DerivationError
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine
from sods.engine.errors import BuildError
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import package_by_name
from sods.store.errors import StoreError
from sods.store.layout import default_db_path, default_store_dir


def add_build_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``build`` command.'''
  build = subparsers.add_parser('build', help='build a .drv file or a named package')
  build.add_argument('--store-dir', default=default_store_dir(), help='store directory')
  build.add_argument('--db', default=str(default_db_path()), help='store database')
  add_daemon_option(build)
  build.add_argument(
    '--log-dir',
    default=None,
    help='local build log directory; daemon builds use the daemon log',
  )
  build.add_argument('--system', default='x86_64-linux', help='target system')
  build.add_argument(
    '--builder-command',
    default=None,
    metavar='CMD',
    help='build over a stdio builder, e.g. "ssh host sods builder --stdio"',
  )
  build.add_argument(
    '--check',
    action='store_true',
    help='rebuild a valid derivation and compare its NAR hash',
  )
  build.add_argument('derivation', metavar='DRV|PACKAGE')


def run_build_command(arguments: argparse.Namespace) -> int:
  '''Dispatch the ``build`` command.'''
  try:
    if arguments.builder_command and (
      arguments.daemon or arguments.daemon_socket is not None
    ):
      raise SodsError('--builder-command cannot be combined with --daemon')
    store_context = (
      CommandStore(shlex.split(arguments.builder_command))
      if arguments.builder_command
      else open_store(arguments)
    )
    with store_context as store:
      target = Path(arguments.derivation)
      if target.exists() and target.is_file():
        graph = DerivationGraph(store.store_dir)
        loaded: dict[Path, Derivation] = {}

        def load(path: Path) -> Derivation:
          if path in loaded:
            return loaded[path]
          data = path.read_bytes()
          derivation = read_drv(data, store.store_dir)
          for input_path in derivation.input_drvs:
            load(Path(input_path.path))
          expected = graph.add(derivation)
          try:
            actual = StorePath.parse(str(path), store.store_dir)
          except InvalidStorePath:
            actual = None
          if actual is not None and actual != expected:
            raise BuildError(f'{path}: file content maps to {expected}, not {actual}')
          loaded[path] = derivation
          return derivation

        derivation = load(target)
      else:
        plan = PackagePlan(store, system=arguments.system)
        derivation = plan.derivation(package_by_name(arguments.derivation))
        graph = plan.graph

      sandbox = BwrapSandbox()
      engine = BuildEngine(
        store,
        graph,
        sandbox,
        log_dir=Path(arguments.log_dir) if arguments.log_dir else None,
      )
      result = build_derivation(store, graph, derivation, engine, check=arguments.check)
      if not result.built:
        print('already built')
      for name, path in result.outputs.items():
        print(f'{name} {path}')
      if result.log_path is not None:
        print(f'log {result.log_path}')
      return 0
  except (
    OSError,
    StoreError,
    DerivationError,
    BuildError,
    SodsError,
    ValueError,
  ) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
