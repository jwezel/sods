'''``sods c4``: compare a SODS output with the same Guix output.'''

from __future__ import annotations

import argparse
import json
import sys

from sods.c4 import C4Error, compare
from sods.core.errors import SodsError


def add_c4_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``c4`` command.'''
  c4 = subparsers.add_parser(
    'c4', help='compare a SODS output with the same Guix output'
  )
  commands = c4.add_subparsers(dest='c4_command', required=True)
  compare_parser = commands.add_parser(
    'compare', help='compare one SODS store path against Guix'
  )
  compare_parser.add_argument('--package', required=True, metavar='NAME')
  compare_parser.add_argument('--path', required=True, metavar='PATH')
  compare_parser.add_argument('--guix', default='guix', metavar='FILE')
  compare_parser.add_argument('--system', default='x86_64-linux')
  compare_parser.add_argument(
    '--output', default='out', metavar='NAME', help='output name (default: out)'
  )
  compare_parser.add_argument(
    '--timeout', type=float, default=3600.0, metavar='SECONDS'
  )
  compare_parser.add_argument('--json', action='store_true')


def run_c4_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods c4``.'''
  try:
    if arguments.c4_command == 'compare':
      return _compare(arguments)
  except (C4Error, OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  print('sods: unknown c4 command', file=sys.stderr)
  return 2


def _compare(arguments: argparse.Namespace) -> int:
  result = compare(
    arguments.guix,
    arguments.package,
    arguments.path,
    system=arguments.system,
    output=arguments.output,
    build_timeout=arguments.timeout,
  )
  if arguments.json:
    print(
      json.dumps(
        {
          'package': result.package,
          'output': result.output,
          'sod_path': result.sod_path,
          'guix_path': result.guix_path,
          'sod_hash': result.sod_hash.base32(),
          'guix_hash': result.guix_hash.base32(),
          'equal': result.equal,
        },
        indent=2,
        sort_keys=True,
      )
    )
  else:
    print(f'package {result.package} output {result.output}')
    print(f'sods {result.sod_path} {result.sod_hash.base32()}')
    print(f'guix {result.guix_path} {result.guix_hash.base32()}')
    print('equal yes' if result.equal else 'equal no')
  return 0 if result.equal else 1
