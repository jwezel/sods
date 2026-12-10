'''``sods import``: generate package values from external indexes.'''

from __future__ import annotations

import argparse
import json
import sys

from sods.core.errors import SodsError
from sods.importers import crates as crates_importer
from sods.importers import git as git_importer
from sods.importers import hackage as hackage_importer
from sods.importers import pypi as pypi_importer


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
  pypi.add_argument('--index-url', default=pypi_importer.DEFAULT_INDEX)
  pypi.add_argument('--json', action='store_true')

  crates = commands.add_parser('crates', help='import a crates.io release')
  crates.add_argument('name', metavar='CRATE')
  crates.add_argument('--version', default=None)
  crates.add_argument(
    '--name', dest='package_name', default=None, help='SODS package name'
  )
  crates.add_argument('--index-url', default=crates_importer.DEFAULT_INDEX)
  crates.add_argument('--json', action='store_true')

  git = commands.add_parser('git', help='import a git repository revision')
  git.add_argument('url', metavar='URL')
  git.add_argument('--rev', default='HEAD')
  git.add_argument('--version', default=None)
  git.add_argument('--name', default=None, help='SODS package name')
  git.add_argument('--json', action='store_true')

  hackage = commands.add_parser('hackage', help='import a Hackage release')
  hackage.add_argument('name', metavar='PACKAGE')
  hackage.add_argument('--version', default=None)
  hackage.add_argument(
    '--name', dest='package_name', default=None, help='SODS package name'
  )
  hackage.add_argument('--index-url', default=hackage_importer.DEFAULT_INDEX)
  hackage.add_argument('--json', action='store_true')


def run_import_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods import``.'''
  try:
    payload: dict[str, object]
    rendered: str
    if arguments.import_command == 'pypi':
      release = pypi_importer.fetch_project(
        arguments.project,
        version=arguments.version,
        index_url=arguments.index_url,
      )
      value = pypi_importer.package_from_release(release, name=arguments.name)
      payload = pypi_importer.release_payload(release, value)
      rendered = pypi_importer.render_package(value)
    elif arguments.import_command == 'crates':
      crate = crates_importer.fetch_crate(
        arguments.name,
        version=arguments.version,
        index_url=arguments.index_url,
      )
      value = crates_importer.package_from_release(crate, name=arguments.package_name)
      payload = crates_importer.release_payload(crate, value)
      rendered = crates_importer.render_package(value)
    elif arguments.import_command == 'git':
      revision = git_importer.fetch_git(
        arguments.url,
        rev=arguments.rev,
        name=arguments.name,
        version=arguments.version,
      )
      value = git_importer.package_from_revision(revision)
      payload = git_importer.release_payload(revision, value)
      rendered = git_importer.render_package(value)
    elif arguments.import_command == 'hackage':
      hackage = hackage_importer.fetch_hackage(
        arguments.name,
        version=arguments.version,
        index_url=arguments.index_url,
      )
      value = hackage_importer.package_from_release(
        hackage, name=arguments.package_name
      )
      payload = hackage_importer.release_payload(hackage, value)
      rendered = hackage_importer.render_package(value)
    else:
      raise SodsError(f'unknown import command: {arguments.import_command}')
    if arguments.json:
      print(json.dumps(payload, indent=2, sort_keys=True))
    else:
      print(rendered, end='')
    return 0
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
