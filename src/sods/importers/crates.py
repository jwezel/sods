'''Crates.io importer: select a crate version and emit a package value.'''

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

from sods.core.hashing import Hash
from sods.core.values import record
from sods.importers.common import render_package as render_common
from sods.importers.common import source_payload
from sods.pkgs.buildsystems import cargo_build_system
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package, package

DEFAULT_INDEX = 'https://crates.io'


@record
class CrateRelease:
  '''One crates.io release.'''

  name: str
  version: str
  url: str
  sha256: Hash
  summary: str = ''
  home_page: str = ''
  license: str = ''


def default_package_name(name: str) -> str:
  '''Return the Guix-style package name for a crate.'''
  normalized = re.sub(r'[^A-Za-z0-9._+-]', '-', name)
  return normalized if normalized.startswith('rust-') else f'rust-{normalized}'


def _text(value: object) -> str:
  return value if isinstance(value, str) else ''


def release_from_index(
  data: dict[str, object], *, version: str | None = None
) -> CrateRelease:
  '''Select a crate version from a crates.io API response.'''
  crate = data.get('crate')
  versions = data.get('versions')
  if not isinstance(crate, dict) or not isinstance(versions, list):
    raise PackageError('invalid crates.io metadata')
  name = _text(crate.get('name'))
  if not name:
    raise PackageError('crates.io metadata has no crate name')
  selected = version or (
    _text(crate.get('max_stable_version'))
    or _text(crate.get('max_version'))
    or _text(crate.get('newest_version'))
  )
  if not selected:
    raise PackageError(f'{name}: crates.io metadata has no version')
  entry = next(
    (
      item
      for item in versions
      if isinstance(item, dict) and _text(item.get('num')) == selected
    ),
    None,
  )
  if entry is None:
    raise PackageError(f'{name}: no crates.io release {selected}')

  path = _text(entry.get('dl_path')) or (f'/api/v1/crates/{name}/{selected}/download')
  url = urllib.parse.urljoin(f'{DEFAULT_INDEX}/', path)
  checksum = _text(entry.get('checksum'))
  if not checksum:
    raise PackageError(f'{name} {selected}: no sha256 checksum')
  try:
    sha256 = Hash.from_hex(checksum)
  except ValueError as error:
    raise PackageError(f'{name} {selected}: invalid checksum {checksum!r}') from error

  return CrateRelease(
    name=name,
    version=selected,
    url=url,
    sha256=sha256,
    summary=_text(crate.get('description')),
    home_page=_text(crate.get('homepage')) or _text(crate.get('repository')),
    license=_text(crate.get('license')) or _text(entry.get('license')),
  )


def fetch_crate(
  name: str,
  *,
  version: str | None = None,
  index_url: str = DEFAULT_INDEX,
) -> CrateRelease:
  '''Fetch crate metadata from a crates.io-compatible index.'''
  quoted = urllib.parse.quote(name, safe='')
  url = f'{index_url.rstrip("/")}/api/v1/crates/{quoted}'
  try:
    with urllib.request.urlopen(url, timeout=60) as response:
      data = json.loads(response.read().decode('utf-8'))
  except (OSError, ValueError) as error:
    raise PackageError(
      f'cannot fetch crates.io metadata for {name}: {error}'
    ) from error
  if not isinstance(data, dict):
    raise PackageError(f'{name}: invalid crates.io metadata')
  return release_from_index(data, version=version)


def package_from_release(release: CrateRelease, *, name: str | None = None) -> Package:
  '''Build a package value from a selected crate release.'''
  package_name = name or default_package_name(release.name)
  return package(
    name=package_name,
    version=release.version,
    source=origin(
      name=f'{package_name}-{release.version}',
      sha256=release.sha256,
      url=release.url,
    ),
    build_system=cargo_build_system,
    impure_host_toolchain=True,
    synopsis=release.summary,
    home_page=release.home_page,
    license=release.license,
  )


def render_package(value: Package) -> str:
  '''Render a generated crate package.'''
  return render_common(value, 'cargo_build_system')


def release_payload(release: CrateRelease, value: Package) -> dict[str, object]:
  '''Return a JSON-compatible view of the import.'''
  payload = source_payload(value)
  payload['crate'] = release.name
  return payload
