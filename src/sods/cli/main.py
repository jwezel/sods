'''Command-line entry points.

The CLI is deliberately thin and stdlib-only: it must run before any package
has been built, including before SODS itself is available in a profile.
'''

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from sods import __version__
from sods.cli.build import add_build_parser, run_build_command
from sods.cli.bootstrap import add_bootstrap_parser, run_bootstrap_command
from sods.cli.builder import add_builder_parser, run_builder_command
from sods.cli.c4 import add_c4_parser, run_c4_command
from sods.cli.cache import add_cache_parser, run_cache_command
from sods.cli.copy import add_copy_parser, run_copy_command
from sods.cli.daemon import add_daemon_parser, run_daemon_command
from sods.cli.doctor import add_doctor_parser, run_doctor_command
from sods.cli.importer import add_import_parser, run_import_command
from sods.cli.init import add_init_parser, run_init_command
from sods.cli.repl import add_repl_parser, run_repl_command
from sods.cli.shell import add_shell_parser, run_shell_command
from sods.cli.system import add_system_parser, run_system_command
from sods.cli.manage import add_manage_parsers, run_manage_command
from sods.cli.drv import add_drv_parser, run_drv_command
from sods.cli.store import add_store_parser, run_store_command
from sods.cli.verify import add_verify_parser, run_verify_command
from sods.core.hashing import sha256


def build_parser() -> argparse.ArgumentParser:
  '''Build the top-level argument parser.'''
  parser = argparse.ArgumentParser(
    prog='sods',
    description='SOftware Distribution System',
  )
  parser.add_argument('--version', action='version', version=f'sods {__version__}')
  subparsers = parser.add_subparsers(dest='command')

  subparsers.add_parser('version', help='print the SODS version')

  add_init_parser(subparsers)
  add_doctor_parser(subparsers)
  add_store_parser(subparsers)
  add_drv_parser(subparsers)
  add_build_parser(subparsers)
  add_verify_parser(subparsers)
  add_manage_parsers(subparsers)
  add_daemon_parser(subparsers)
  add_system_parser(subparsers)
  add_import_parser(subparsers)
  add_shell_parser(subparsers)
  add_repl_parser(subparsers)
  add_cache_parser(subparsers)
  add_copy_parser(subparsers)
  add_builder_parser(subparsers)
  add_bootstrap_parser(subparsers)
  add_c4_parser(subparsers)

  hash_parser = subparsers.add_parser(
    'hash', help='hash files the way Guix package sources do'
  )
  hash_parser.add_argument('paths', nargs='+', metavar='FILE')
  hash_parser.add_argument(
    '--format',
    choices=('base32', 'hex', 'sri'),
    default='base32',
    help='output format (default: base32, as used in Guix sources)',
  )
  hash_parser.add_argument(
    '--bare', action='store_true', help='print only the hash, without the file name'
  )
  return parser


def main(argv: Sequence[str] | None = None) -> int:
  '''Run the command line.'''
  parser = build_parser()
  arguments = parser.parse_args(argv)
  if arguments.command == 'version':
    print(f'sods {__version__}')
    return 0
  if arguments.command == 'init':
    return run_init_command(arguments)
  if arguments.command == 'doctor':
    return run_doctor_command(arguments)
  if arguments.command == 'hash':
    return hash_files(arguments)
  if arguments.command == 'store':
    return run_store_command(arguments)
  if arguments.command == 'drv':
    return run_drv_command(arguments)
  if arguments.command == 'build':
    return run_build_command(arguments)
  if arguments.command == 'verify':
    return run_verify_command(arguments)
  if arguments.command == 'daemon':
    return run_daemon_command(arguments)
  if arguments.command == 'system':
    return run_system_command(arguments)
  if arguments.command == 'import':
    return run_import_command(arguments)
  if arguments.command == 'shell':
    return run_shell_command(arguments)
  if arguments.command == 'repl':
    return run_repl_command(arguments)
  if arguments.command == 'cache':
    return run_cache_command(arguments)
  if arguments.command == 'copy':
    return run_copy_command(arguments)
  if arguments.command == 'builder':
    return run_builder_command(arguments)
  if arguments.command == 'bootstrap':
    return run_bootstrap_command(arguments)
  if arguments.command == 'c4':
    return run_c4_command(arguments)
  if arguments.command in {
    'install',
    'remove',
    'upgrade',
    'list-generations',
    'roll-back',
    'delete-generations',
    'gc',
    'size',
    'graph',
    'describe',
    'substitute',
  }:
    return run_manage_command(arguments)
  parser.print_help()
  return 0


def hash_files(arguments: argparse.Namespace) -> int:
  '''Hash the requested files.'''
  status = 0
  for path in arguments.paths:
    try:
      digest = sha256(Path(path).read_bytes())
    except OSError as error:
      print(f'sods: {path}: {error}', file=sys.stderr)
      status = 1
      continue
    if arguments.format == 'hex':
      rendered = digest.hexdigest
    elif arguments.format == 'sri':
      rendered = digest.sri()
    else:
      rendered = digest.base32()
    if arguments.bare:
      print(rendered)
    else:
      print(f'{rendered}  {path}')
  return status
