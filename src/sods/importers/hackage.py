'''Hackage importer: select a Hackage release and emit a package value.'''

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

from sods.core.hashing import Hash, sha256
from sods.core.values import record
from sods.importers.common import render_package as render_common
from sods.importers.common import source_payload
from sods.pkgs.buildsystems import haskell_build_system
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package, package

DEFAULT_INDEX = 'https://hackage.haskell.org'


@record
class HackageRelease:
  '''One Hackage source distribution.'''

  name: str
  version: str
  url: str
  sha256: Hash


def default_package_name(name: str) -> str:
  '''Return the Guix-style package name for a Hackage package.'''
  normalized = re.sub(r'[^A-Za-z0-9._+-]', '-', name)
  return normalized if normalized.startswith('ghc-') else f'ghc-{normalized}'


def versions_from_index(data: dict[str, object]) -> tuple[str, ...]:
  '''Return the normal versions from ``preferred.json``.'''
  versions = data.get('normal-version')
  if not isinstance(versions, list):
    raise PackageError('invalid Hackage preferred.json')
  return tuple(str(version) for version in versions if isinstance(version, str))


def fetch_hackage(
  name: str,
  *,
  version: str | None = None,
  index_url: str = DEFAULT_INDEX,
) -> HackageRelease:
  '''Fetch a Hackage tarball and hash it.'''
  quoted = urllib.parse.quote(name, safe='')
  preferred_url = f'{index_url.rstrip("/")}/package/{quoted}/preferred.json'
  try:
    with urllib.request.urlopen(preferred_url, timeout=60) as response:
      data = json.loads(response.read().decode('utf-8'))
  except (OSError, ValueError) as error:
    raise PackageError(f'cannot fetch Hackage metadata for {name}: {error}') from error
  if not isinstance(data, dict):
    raise PackageError(f'{name}: invalid Hackage metadata')
  versions = versions_from_index(data)
  if not versions:
    raise PackageError(f'{name}: Hackage has no versions')
  selected = version or versions[-1]
  if selected not in versions:
    raise PackageError(f'{name}: no Hackage version {selected}')

  quoted_version = urllib.parse.quote(selected, safe='')
  tarball = (
    f'{index_url.rstrip("/")}/package/{quoted}-{quoted_version}/'
    f'{quoted}-{quoted_version}.tar.gz'
  )
  try:
    with urllib.request.urlopen(tarball, timeout=120) as response:
      payload = response.read()
  except OSError as error:
    raise PackageError(f'{name} {selected}: cannot fetch tarball: {error}') from error
  return HackageRelease(
    name=name, version=selected, url=tarball, sha256=sha256(payload)
  )


def package_from_release(
  release: HackageRelease, *, name: str | None = None
) -> Package:
  '''Build a package value from a selected Hackage release.'''
  package_name = name or default_package_name(release.name)
  return package(
    name=package_name,
    version=release.version,
    source=origin(
      name=f'{package_name}-{release.version}',
      sha256=release.sha256,
      url=release.url,
    ),
    build_system=haskell_build_system,
    impure_host_toolchain=True,
  )


def render_package(value: Package) -> str:
  '''Render a generated Hackage package.'''
  return render_common(value, 'haskell_build_system')


def release_payload(release: HackageRelease, value: Package) -> dict[str, object]:
  '''Return a JSON-compatible view of the import.'''
  payload = source_payload(value)
  payload['hackage'] = release.name
  return payload
