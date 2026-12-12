'''``sods verify``: build a package and confirm it rebuilds identically.'''

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sods.cli.backend import add_daemon_option, build_derivation, open_store
from sods.core.errors import SodsError
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import package_by_name
from sods.store.layout import default_db_path, default_store_dir


def add_verify_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``verify`` command.'''
  verify = subparsers.add_parser(
    'verify', help='build a package and check that it rebuilds identically'
  )
  verify.add_argument('package', metavar='PACKAGE')
  verify.add_argument('--store-dir', default=default_store_dir())
  verify.add_argument('--db', default=str(default_db_path()))
  add_daemon_option(verify)
  verify.add_argument(
    '--log-dir',
    default=None,
    help='local build log directory; daemon builds use the daemon log',
  )
  verify.add_argument('--system', default='x86_64-linux')
  verify.add_argument('--json', action='store_true')


def run_verify_command(arguments: argparse.Namespace) -> int:
  '''Build a package, then rebuild it and compare the outputs.'''
  try:
    package = package_by_name(arguments.package)
    with open_store(arguments) as store:
      plan = PackagePlan(store, system=arguments.system)
      derivation = plan.derivation(package)
      engine = BuildEngine(
        store,
        plan.graph,
        BwrapSandbox(),
        log_dir=Path(arguments.log_dir) if arguments.log_dir else None,
      )
      first = build_derivation(store, plan.graph, derivation, engine)
      checked = build_derivation(store, plan.graph, derivation, engine, check=True)
      reproducible = bool(checked.built and checked.outputs == first.outputs)
    payload = {
      'package': package.store_name,
      'outputs': {name: path.path for name, path in first.outputs.items()},
      'reproducible': reproducible,
    }
    if arguments.json:
      print(json.dumps(payload, indent=2, sort_keys=True))
    else:
      print(f'package {package.store_name}')
      for name, path in sorted(first.outputs.items()):
        print(f'{name} {path}')
      print('reproducible yes' if reproducible else 'reproducible no')
    return 0 if reproducible else 1
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
