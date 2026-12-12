'''Offline C0 checks for the pinned Guix fixtures.

These do not touch the network. They verify that the JSON transcription and the
exact Guix source block agree, and that every declared hash is a well-formed
SHA-256 in Nix base32.
'''

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from sods.core.hashing import Hash

FIXTURES = Path(__file__).parents[1] / 'fixtures' / 'guix'
PACKAGES = (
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
  'sed',
  'which',
  'xz',
  'zlib',
  'sqlite',
  'tar',
  'python-attrs',
  'zstd',
  'readline',
)
PINNED_COMMIT = '9c91d4c7849d4436b08ac07b28ad185cbd53575c'


def load(package: str) -> dict[str, Any]:
  return json.loads((FIXTURES / f'{package}.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('package', PACKAGES)
def test_fixture_hash_decodes_as_sha256(package: str) -> None:
  source = load(package)['source']
  hashed = Hash.from_base32(source['sha256_base32'])
  assert hashed.hexdigest
  assert hashed.base32() == source['sha256_base32']


@pytest.mark.parametrize('package', PACKAGES)
def test_source_snapshot_agrees_with_json(package: str) -> None:
  fixture = load(package)
  block = (FIXTURES / f'{package}.scm').read_text(encoding='utf-8')
  assert fixture.get('source_version', fixture['version']) in block
  assert fixture['source']['sha256_base32'] in block
  if fixture['guix_commit'] != 'kernel-tool':
    assert fixture['guix_commit'] == PINNED_COMMIT


@pytest.mark.parametrize('package', PACKAGES)
def test_source_addressing_mode(package: str) -> None:
  fixture = load(package)
  source = fixture['source']
  if source['method'] == 'git-fetch':
    assert source['recursive'] is True
    assert source['commit']
    assert source['nar_size'] > 0
  else:
    assert source['method'] == 'url-fetch'
    assert source['recursive'] is False
    assert source['fetch_url'].startswith(('http://', 'https://'))
