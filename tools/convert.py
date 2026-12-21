#!/usr/bin/env python3
'''Generate a SODS package skeleton from a Guix fixture.

This is a development aid, not part of the runtime.  It intentionally emits a
skeleton with the C0 fields filled in; build-system phases and flags still need
a human review against the Guix definition.
'''

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

FIXTURES = Path(__file__).resolve().parents[1] / 'tests' / 'fixtures' / 'guix'

BUILD_SYSTEMS = {
  'gnu-build-system': 'gnu_build_system',
  'pyproject-build-system': 'pyproject_build_system',
  'cmake-build-system': 'cmake_build_system',
}

SYSTEM_IMPORTS = (
  'from sods.pkgs.buildsystems import {build_system}\n'
  'from sods.pkgs.origin import origin\n'
  'from sods.pkgs.package import package\n'
)


def _source_name(fixture: dict[str, Any]) -> str:
  source = fixture['source']
  if source['method'] == 'git-fetch':
    return f"{fixture['name']}-{fixture['version']}"
  parsed = urlparse(str(source['fetch_url']))
  return Path(parsed.path).name


def skeleton(package: str) -> str:
  fixture: dict[str, Any] = json.loads(
    (FIXTURES / f'{package}.json').read_text(encoding='utf-8')
  )
  source = fixture['source']
  build_system = BUILD_SYSTEMS[fixture['build_system']]
  imports = SYSTEM_IMPORTS.format(build_system=build_system)
  common = f"  name={fixture['name']!r},\n" f"  version={fixture['version']!r},\n"
  if source['method'] == 'git-fetch':
    origin = (
      '  source=origin(\n'
      f'    {_source_name(fixture)!r},\n'
      f"    {source['sha256_base32']!r},\n"
      f"    url={source['fetch_url']!r},\n"
      "    method='git-fetch',\n"
      f"    commit={source['commit']!r},\n"
      '    recursive=True,\n'
      '    directory=True,\n'
      '  ),\n'
    )
  else:
    origin = (
      '  source=origin(\n'
      f'    {_source_name(fixture)!r},\n'
      f"    {source['sha256_base32']!r},\n"
      f"    url={source['fetch_url']!r},\n"
      '  ),\n'
    )
  return (
    imports + '\n' + f'package_value = package(\n{common}{origin}'
    f'  build_system={build_system},\n'
    f'  impure_host_toolchain=True,\n'
    f"  synopsis='TODO',\n"
    f"  license='TODO',\n"
    ')\n'
  )


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('package', help='fixture name')
  arguments = parser.parse_args(argv)
  try:
    print(skeleton(arguments.package))
  except (OSError, KeyError, ValueError) as error:
    print(f'convert: {error}', file=sys.stderr)
    return 1
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
