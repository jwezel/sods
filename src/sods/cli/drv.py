'''``sods drv`` subcommands.'''

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sods.core.errors import SodsError
from sods.core.hashing import sha256
from sods.core.storepath import DEFAULT_STORE_DIR, text_path
from sods.drv.canonical import drv_bytes, read_drv
from sods.drv.derivation import Derivation
from sods.drv.errors import DerivationError
from sods.drv.graph import DerivationGraph
from sods.drv.guix import parse_derivation, serialize_derivation, verify


def add_drv_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``drv`` command and its subcommands.'''
  drv = subparsers.add_parser('drv', help='inspect derivation files')
  drv.add_argument(
    '--store-dir',
    default=DEFAULT_STORE_DIR,
    help='store directory used in the file (default: %(default)s)',
  )
  commands = drv.add_subparsers(dest='drv_command', required=True)

  show = commands.add_parser('show', help='print a derivation')
  show.add_argument('file')
  show.add_argument('--json', action='store_true')

  path = commands.add_parser('path', help='print the .drv store path')
  path.add_argument('file')

  hash_parser = commands.add_parser(
    'hash', help='compute the hash and outputs of a closed derivation'
  )
  hash_parser.add_argument('file')

  guix = commands.add_parser(
    'guix', help='verify a Nix/Guix ATerm derivation against its output paths'
  )
  guix.add_argument('file')
  guix.add_argument('--json', action='store_true')
  guix.add_argument(
    '--emit', action='store_true', help='write the canonical ATerm derivation'
  )


def run_drv_command(arguments: argparse.Namespace) -> int:
  '''Dispatch a parsed ``drv`` command.'''
  try:
    if arguments.drv_command == 'guix':
      return _guix(arguments)
    data = Path(arguments.file).read_bytes()
    derivation = read_drv(data, arguments.store_dir)
    if arguments.drv_command == 'show':
      return _show(derivation, arguments)
    if arguments.drv_command == 'path':
      return _path(derivation, data, arguments)
    if arguments.drv_command == 'hash':
      return _hash(derivation, arguments)
  except (OSError, DerivationError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  print('sods: unknown drv command', file=sys.stderr)
  return 2


def _guix(arguments: argparse.Namespace) -> int:
  derivation = parse_derivation(Path(arguments.file).read_bytes())
  if arguments.emit:
    sys.stdout.write(serialize_derivation(derivation).decode('utf-8'))
    return 0
  results = verify(derivation)
  equal = all(result.matches for result in results)
  if arguments.json:
    print(
      json.dumps(
        {
          'name': derivation.name,
          'system': derivation.system,
          'builder': derivation.builder,
          'args': list(derivation.args),
          'env': dict(derivation.env.items()),
          'inputs': {path: sorted(names) for path, names in derivation.inputs.items()},
          'sources': list(derivation.sources),
          'outputs': [
            {
              'name': result.name,
              'declared': result.declared,
              'computed': result.computed,
              'matches': result.matches,
            }
            for result in results
          ],
          'matches': equal,
        },
        indent=2,
      )
    )
    return 0 if equal else 1
  print(f'Name: {derivation.name}')
  for result in results:
    status = 'OK' if result.matches else 'MISMATCH'
    print(f'  {result.name}: {result.computed} ({status})')
    if not result.matches:
      print(f'    declared: {result.declared}')
  return 0 if equal else 1


def _show(derivation: Derivation, arguments: argparse.Namespace) -> int:
  if arguments.json:
    print(json.dumps(_derivation_json(derivation), indent=2))
    return 0
  print(f'Name: {derivation.name}')
  print(f'System: {derivation.system}')
  print(f'Builder: {derivation.builder.value}')
  print(f'Args: {[argument.value for argument in derivation.args]}')
  print('Outputs:')
  for output in derivation.outputs:
    detail = output.hash.render() if output.hash is not None else ''
    print(f'  {output.name}: {output.kind.value} {detail}'.rstrip())
  print('InputDrvs:')
  for path, outputs in derivation.input_drvs.items():
    print(f'  {path}: {", ".join(sorted(outputs))}')
  print('InputSrcs:')
  for path in sorted(derivation.input_srcs, key=str):
    print(f'  {path}')
  return 0


def _derivation_json(derivation: Derivation) -> dict[str, object]:
  return {
    'name': derivation.name,
    'system': derivation.system,
    'builder': derivation.builder.value,
    'args': [argument.value for argument in derivation.args],
    'env': {key: value.value for key, value in derivation.env.items()},
    'outputs': [
      {
        'name': output.name,
        'kind': output.kind.value,
        'hash': str(output.hash) if output.hash is not None else None,
        'recursive': output.recursive,
      }
      for output in derivation.outputs
    ],
    'input_drvs': {
      str(path): sorted(outputs) for path, outputs in derivation.input_drvs.items()
    },
    'input_srcs': sorted(str(path) for path in derivation.input_srcs),
    'allowed_references': (
      None
      if derivation.allowed_references is None
      else sorted(str(path) for path in derivation.allowed_references)
    ),
    'substitutable': derivation.substitutable,
    'timeout': derivation.timeout,
    'cores': derivation.cores,
    'local_build': derivation.local_build,
    'sandbox': derivation.sandbox,
    'impure_host_toolchain': derivation.impure_host_toolchain,
  }


def _path(derivation: Derivation, data: bytes, arguments: argparse.Namespace) -> int:
  references = frozenset(derivation.input_drvs) | derivation.input_srcs
  path = text_path(
    f'{derivation.name}.drv',
    sha256(data),
    references,
    store_dir=arguments.store_dir,
  )
  print(path)
  return 0


def _hash(derivation: Derivation, arguments: argparse.Namespace) -> int:
  if derivation.input_drvs:
    raise DerivationError(
      'cannot hash a .drv with input derivations without loading them'
    )
  graph = DerivationGraph(arguments.store_dir)
  graph.add(derivation)
  print(graph.hash(derivation))
  for name, path in graph.output_paths(derivation).items():
    print(f'{name} {path}')
  return 0
