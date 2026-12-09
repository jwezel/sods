'''``sods import``: generate package values from external indexes.'''

from __future__ import annotations

import argparse
import json
import sys

from sods.core.errors import SodsError
from sods.importers.pypi import (
  DEFAULT_INDEX,
  fetch_project,
  package_from_release,
  release_payload,
  render_package,
)


def add_import_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``import`` command and its subcommands.'''
  importer = subparsers.add_parser('import', help='generate package definitions')
  commands = importer.add_subparsers(dest='import_command', required=True)

  pypi = commands.add_parser('pypi', help='import a PyPI source distribution')
  pypi.add_argument('project', metavar='PROJECT')
  pypi.add_argument('--version', default=None)
  pypi.add_argument('--name', default=None, help='SODS package name')
  pypi.add_argument('--index-url', default=DEFAULT_INDEX)
  pypi.add_argument('--json', action='store_true')


def run_import_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods import``.'''
  try:
    release = fetch_project(
      arguments.project,
      version=arguments.version,
      index_url=arguments.index_url,
    )
    value = package_from_release(release, name=arguments.name)
    if arguments.json:
      print(json.dumps(release_payload(release, value), indent=2, sort_keys=True))
    else:
      print(render_package(value), end='')
    return 0
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
