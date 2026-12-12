'''NAR compatibility against a real binary cache.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import urllib.request
from pathlib import Path

import pytest

from sods.core.hashing import Hash, sha256
from sods.store.nar import dump_path

pytestmark = pytest.mark.network

FIXTURES = Path(__file__).parents[1] / 'fixtures' / 'nix'
NARINFO = FIXTURES / 'hello-2.12.3.tar.gz.narinfo'
TARBALL_URL = 'https://mirrors.kernel.org/gnu/hello/hello-2.12.3.tar.gz'
NAR_URL = (
  'https://cache.nixos.org/nar/'
  '0fsxp2bgcinx2wmqw6w5x82j2bmsvl87ls3szxvffn4f5za9ipyi.nar.zst'
)


def narinfo_field(name: str) -> str:
  for line in NARINFO.read_text(encoding='utf-8').splitlines():
    key, separator, value = line.partition(': ')
    if separator and key == name:
      return value
  raise AssertionError(f'missing narinfo field {name!r}')


def test_nar_of_the_hello_tarball_is_byte_identical_to_nix(tmp_path: Path) -> None:
  zstd = pytest.importorskip('compression.zstd')
  with urllib.request.urlopen(TARBALL_URL, timeout=60) as response:
    tarball = tmp_path / 'hello-2.12.3.tar.gz'
    tarball.write_bytes(response.read())

  with urllib.request.urlopen(NAR_URL, timeout=60) as response:
    expected = zstd.decompress(response.read())

  actual = dump_path(tarball)
  assert actual == expected
  assert len(actual) == int(narinfo_field('NarSize'))
  assert sha256(actual) == Hash.parse(narinfo_field('NarHash'))
