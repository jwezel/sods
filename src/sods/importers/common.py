'''Shared rendering for generated package definitions.'''

from __future__ import annotations

import re

from sods.pkgs.errors import PackageError
from sods.pkgs.package import Package


def identifier(name: str) -> str:
  '''Return a Python identifier for a package name.'''
  value = re.sub(r'\W+', '_', name)
  if not value or value[0].isdigit():
    value = f'package_{value}'
  return value


def render_package(value: Package, build_system: str) -> str:
  '''Render ``value`` as a Python package definition.'''
  source = value.source
  if source is None:
    raise PackageError(f'{value.name}: generated package has no source')
  lines = [
    f'from sods.pkgs.buildsystems import {build_system}',
    'from sods.pkgs.origin import origin',
    'from sods.pkgs.package import package',
    '',
    f'{identifier(value.name)} = package(',
    f'  name={value.name!r},',
    f'  version={value.version!r},',
    '  source=origin(',
    f'    name={source.name!r},',
    f'    url={source.url!r},',
    f'    sha256={source.sha256.base32()!r},',
  ]
  if source.method == 'git-fetch':
    lines += [
      "    method='git-fetch',",
      f'    commit={source.commit!r},',
      '    recursive=True,',
      '    directory=True,',
    ]
  lines += [
    '  ),',
    f'  build_system={build_system},',
    '  impure_host_toolchain=True,',
    f'  synopsis={value.synopsis!r},',
    f'  home_page={value.home_page!r},',
    f'  license={value.license!r},',
    ')',
    '',
  ]
  return '\n'.join(lines)


def source_payload(value: Package) -> dict[str, object]:
  '''Return the common JSON view of a generated package.'''
  source = value.source
  if source is None:
    raise PackageError(f'{value.name}: generated package has no source')
  payload: dict[str, object] = {
    'package': value.name,
    'version': value.version,
    'url': source.url,
    'sha256': source.sha256.base32(),
    'sha256_hex': source.sha256.hexdigest,
    'synopsis': value.synopsis,
    'home_page': value.home_page,
    'license': value.license,
  }
  if source.method == 'git-fetch':
    payload['commit'] = source.commit
    payload['method'] = 'git-fetch'
  return payload
