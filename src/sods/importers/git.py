'''Git importer: clone a revision and emit a git-fetch package.'''

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import urllib.parse
from pathlib import Path

from sods.core.hashing import Hash, sha256
from sods.core.values import record
from sods.importers.common import render_package as render_common
from sods.importers.common import source_payload
from sods.pkgs.buildsystems import copy_build_system
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package, package
from sods.store.nar import dump_path


@record
class GitRevision:
  '''A checkout, its commit, and the NAR hash of the tree without ``.git``.'''

  url: str
  name: str
  version: str
  commit: str
  sha256: Hash


def default_package_name(url: str, *, name: str | None = None) -> str:
  '''Return a package name from an explicit name or the repository basename.'''
  if name:
    return name
  path = urllib.parse.urlparse(url).path.rstrip('/')
  basename = Path(path).name
  if basename.endswith('.git'):
    basename = basename[:-4]
  normalized = re.sub(r'[^A-Za-z0-9._+-]', '-', basename).lower()
  return normalized or 'git-source'


def fetch_git(
  url: str,
  *,
  rev: str = 'HEAD',
  name: str | None = None,
  version: str | None = None,
) -> GitRevision:
  '''Clone ``url`` at ``rev`` and hash the checkout without its history.'''
  temporary = Path(tempfile.mkdtemp(prefix='sods-git-'))
  checkout = temporary / 'checkout'
  try:
    try:
      subprocess.run(
        ['git', 'clone', '--quiet', url, str(checkout)],
        check=True,
        capture_output=True,
      )
      subprocess.run(
        ['git', '-C', str(checkout), 'checkout', '--quiet', rev],
        check=True,
        capture_output=True,
      )
      completed = subprocess.run(
        ['git', '-C', str(checkout), 'rev-parse', 'HEAD'],
        check=True,
        capture_output=True,
        text=True,
      )
    except FileNotFoundError as error:
      raise PackageError('git is not installed') from error
    except subprocess.CalledProcessError as error:
      detail = error.stderr.decode('utf-8', 'replace').strip()
      raise PackageError(
        f'git failed for {url}: {detail or error.returncode}'
      ) from error
    except OSError as error:
      raise PackageError(f'cannot run git: {error}') from error
    commit = completed.stdout.strip()
    if not commit:
      raise PackageError(f'{url}: git returned no commit')
    shutil.rmtree(checkout / '.git')
    digest = sha256(dump_path(checkout))
    package_name = default_package_name(url, name=name)
    return GitRevision(
      url=url,
      name=package_name,
      version=version or commit[:12],
      commit=commit,
      sha256=digest,
    )
  finally:
    shutil.rmtree(temporary, ignore_errors=True)


def package_from_revision(revision: GitRevision) -> Package:
  '''Build a package value from a checked-out revision.'''
  return package(
    name=revision.name,
    version=revision.version,
    source=origin(
      name=f'{revision.name}-{revision.version}',
      sha256=revision.sha256,
      url=revision.url,
      method='git-fetch',
      commit=revision.commit,
      recursive=True,
      directory=True,
    ),
    build_system=copy_build_system,
    impure_host_toolchain=True,
    synopsis=f'Git checkout of {revision.url}',
    home_page=revision.url,
    license='',
  )


def render_package(value: Package) -> str:
  '''Render a generated git package.'''
  return render_common(value, 'copy_build_system')


def release_payload(revision: GitRevision, value: Package) -> dict[str, object]:
  '''Return a JSON-compatible view of the import.'''
  payload = source_payload(value)
  payload['commit'] = revision.commit
  payload['method'] = 'git-fetch'
  return payload
