'''PyPI importer: turn a PyPI sdist into an Origin and Package.

The metadata fetch is effectful; selecting the release and building the value
are pure, so the importer is testable against a local index.
'''

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from sods.core.hashing import Hash
from sods.core.values import record
from sods.pkgs.buildsystems import pyproject_build_system
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package, package

DEFAULT_INDEX = 'https://pypi.org'


@record
class PypiRelease:
  '''One source distribution and the project metadata around it.'''

  project: str
  version: str
  url: str
  filename: str
  sha256: Hash
  summary: str = ''
  home_page: str = ''
  license: str = ''


def default_package_name(project: str) -> str:
  '''Return the Guix-style package name for a PyPI project.'''
  normalized = re.sub(r'[-_.]+', '-', project).lower()
  if normalized.startswith('python-'):
    return normalized
  return f'python-{normalized}'


def _text(value: object) -> str:
  return value if isinstance(value, str) else ''


def _home_page(info: dict[str, object]) -> str:
  direct = _text(info.get('home_page')) or _text(info.get('project_url'))
  urls = info.get('project_urls')
  if isinstance(urls, dict):
    for key in (
      'Homepage',
      'Home-page',
      'Source',
      'Source Code',
      'GitHub',
      'Repository',
      'Documentation',
    ):
      candidate = _text(urls.get(key))
      if candidate:
        return candidate
  return direct


def _license(info: dict[str, object]) -> str:
  for key in ('license_expression', 'license'):
    value = _text(info.get(key))
    if value and value.upper() != 'UNKNOWN':
      return value
  classifiers = info.get('classifiers')
  if isinstance(classifiers, list):
    for item in classifiers:
      if isinstance(item, str) and item.startswith('License ::'):
        return item.rsplit(' :: ', 1)[-1]
  return ''


def _sdist(files: object) -> dict[str, object] | None:
  if not isinstance(files, list):
    return None
  for item in files:
    if isinstance(item, dict) and item.get('packagetype') == 'sdist':
      return item
  return None


def _latest_sdist(
  releases: dict[object, object], project: str
) -> tuple[str, dict[str, object]]:
  candidates: list[tuple[str, str, dict[str, object]]] = []
  for version, files in releases.items():
    sdist = _sdist(files)
    if sdist is None:
      continue
    uploaded = _text(sdist.get('upload_time_iso_8601')) or _text(
      sdist.get('upload_time')
    )
    candidates.append((uploaded, str(version), sdist))
  if not candidates:
    raise PackageError(f'{project}: no source distribution')
  candidates.sort(key=lambda item: item[0])
  _, version, sdist = candidates[-1]
  return version, sdist


def release_from_index(
  data: dict[str, object], *, version: str | None = None
) -> PypiRelease:
  '''Select a source distribution from a PyPI JSON response.'''
  info = data.get('info')
  releases = data.get('releases')
  if not isinstance(info, dict) or not isinstance(releases, dict):
    raise PackageError('invalid PyPI metadata')
  project = _text(info.get('name'))
  if not project:
    raise PackageError('PyPI metadata has no project name')

  selected = version or _text(info.get('version'))
  sdist = _sdist(releases.get(selected))
  if sdist is None and version is None:
    selected, sdist = _latest_sdist(releases, project)
  if sdist is None:
    raise PackageError(f'{project}: no source distribution for {selected}')

  url = _text(sdist.get('url'))
  if not url:
    raise PackageError(f'{project} {selected}: sdist has no URL')
  digests = sdist.get('digests')
  digest = _text(digests.get('sha256')) if isinstance(digests, dict) else ''
  if not digest:
    raise PackageError(f'{project} {selected}: sdist has no sha256 digest')
  try:
    sha256 = Hash.from_hex(digest)
  except ValueError as error:
    raise PackageError(
      f'{project} {selected}: invalid sha256 digest: {digest!r}'
    ) from error

  return PypiRelease(
    project=project,
    version=selected,
    url=url,
    filename=_text(sdist.get('filename')) or Path(url).name,
    sha256=sha256,
    summary=_text(info.get('summary')),
    home_page=_home_page(info),
    license=_license(info),
  )


def fetch_project(
  project: str,
  *,
  version: str | None = None,
  index_url: str = DEFAULT_INDEX,
) -> PypiRelease:
  '''Fetch project metadata from a PyPI-compatible index.'''
  name = urllib.parse.quote(project, safe='')
  url = f'{index_url.rstrip("/")}/pypi/{name}/json'
  try:
    with urllib.request.urlopen(url, timeout=60) as response:
      data = json.loads(response.read().decode('utf-8'))
  except (OSError, ValueError) as error:
    raise PackageError(f'cannot fetch PyPI metadata for {project}: {error}') from error
  if not isinstance(data, dict):
    raise PackageError(f'{project}: invalid PyPI metadata')
  return release_from_index(data, version=version)


def package_from_release(release: PypiRelease, *, name: str | None = None) -> Package:
  '''Build a package value from a selected release.'''
  package_name = name or default_package_name(release.project)
  return package(
    name=package_name,
    version=release.version,
    source=origin(
      name=f'{package_name}-{release.version}',
      sha256=release.sha256,
      url=release.url,
    ),
    build_system=pyproject_build_system,
    impure_host_toolchain=True,
    synopsis=release.summary,
    home_page=release.home_page,
    license=release.license,
  )


def _identifier(name: str) -> str:
  identifier = re.sub(r'\W+', '_', name)
  if not identifier or identifier[0].isdigit():
    identifier = f'package_{identifier}'
  return identifier


def render_package(value: Package) -> str:
  '''Render a package as a Python definition.'''
  source = value.source
  if source is None:
    raise PackageError(f'{value.name}: generated package has no source')
  lines = [
    'from sods.pkgs.buildsystems import pyproject_build_system',
    'from sods.pkgs.origin import origin',
    'from sods.pkgs.package import package',
    '',
    f'{_identifier(value.name)} = package(',
    f'  name={value.name!r},',
    f'  version={value.version!r},',
    '  source=origin(',
    f'    name={source.name!r},',
    f'    url={source.url!r},',
    f'    sha256={source.sha256.base32()!r},',
    '  ),',
    '  build_system=pyproject_build_system,',
    '  impure_host_toolchain=True,',
    f'  synopsis={value.synopsis!r},',
    f'  home_page={value.home_page!r},',
    f'  license={value.license!r},',
    ')',
    '',
  ]
  return '\n'.join(lines)


def release_payload(release: PypiRelease, value: Package) -> dict[str, object]:
  '''Return a JSON-compatible view of the import.'''
  return {
    'package': value.name,
    'project': release.project,
    'version': release.version,
    'url': release.url,
    'filename': release.filename,
    'sha256': release.sha256.base32(),
    'sha256_hex': release.sha256.hexdigest,
    'summary': release.summary,
    'home_page': release.home_page,
    'license': release.license,
  }
