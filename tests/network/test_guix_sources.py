'''C0 source verification against the real upstream sources.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import json
import shutil
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from sods.core.hashing import sha256
from sods.store.nar import dump_path

pytestmark = pytest.mark.network

FIXTURES = Path(__file__).parents[1] / 'fixtures' / 'guix'
FLAT_PACKAGES = (
  'bash',
  'bc',
  'bison',
  'bzip2',
  'coreutils',
  'diffutils',
  'ed',
  'file',
  'flex',
  'gawk',
  'findutils',
  'grep',
  'gzip',
  'hello',
  'lzip',
  'm4',
  'ncurses',
  'make',
  'patch',
  'readline',
  'sed',
  'which',
  'xz',
  'zlib',
  'sqlite',
  'tar',
  'zstd',
)


def load(package: str) -> dict[str, Any]:
  return json.loads((FIXTURES / f'{package}.json').read_text(encoding='utf-8'))


def mirror_url(url: str) -> str:
  '''Prefer a working GNU mirror when the canonical host is down.'''
  prefix = 'https://ftp.gnu.org/gnu/'
  if url.startswith(prefix):
    return url.replace(prefix, 'https://mirrors.kernel.org/gnu/', 1)
  return url


@pytest.mark.parametrize('package', FLAT_PACKAGES)
def test_flat_source_hash_matches_guix(package: str) -> None:
  source = load(package)['source']
  with urllib.request.urlopen(mirror_url(source['fetch_url']), timeout=120) as response:
    payload = response.read()
  assert sha256(payload).base32() == source['sha256_base32']


def test_git_source_nar_hash_matches_guix(tmp_path: Path) -> None:
  git = shutil.which('git')
  if git is None:
    pytest.skip('git is not installed')
  source = load('python-attrs')['source']
  checkout = tmp_path / 'checkout'
  subprocess.run(
    [
      git,
      'clone',
      '--quiet',
      '--depth',
      '1',
      '--branch',
      source['commit'],
      source['fetch_url'],
      str(checkout),
    ],
    check=True,
    capture_output=True,
  )
  shutil.rmtree(checkout / '.git')
  nar = dump_path(checkout)
  assert sha256(nar).base32() == source['sha256_base32']
  assert len(nar) == source['nar_size']
