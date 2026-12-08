from __future__ import annotations

from pathlib import Path

import pytest

from sods.core.errors import InvalidStorePath
from sods.core.hashing import Hash, sha256
from sods.core.storepath import (
  DEFAULT_STORE_DIR,
  StorePath,
  fixed_output_path,
  make_store_path,
  output_path,
  output_path_name,
  source_path,
  text_path,
  valid_store_dir,
)

FIXTURES = Path(__file__).parent.parent / 'fixtures'
NARINFO = FIXTURES / 'nix' / 'hello-2.12.3.tar.gz.narinfo'
ZERO_HASH = '0' * 32


def narinfo_field(name: str) -> str:
  for line in NARINFO.read_text(encoding='utf-8').splitlines():
    key, separator, value = line.partition(': ')
    if separator and key == name:
      return value
  raise AssertionError(f'missing narinfo field {name!r}')


def test_fixed_output_path_matches_a_real_nix_cache_entry() -> None:
  content_hash = Hash.from_base32(narinfo_field('CA').rsplit(':', 1)[-1])
  path = fixed_output_path('hello-2.12.3.tar.gz', content_hash, store_dir='/nix/store')
  assert str(path) == narinfo_field('StorePath')
  assert path.hash_part == 'wj7phsmi7ncidl8k00p489krqss7n9sd'


def test_store_directory_is_part_of_the_hash() -> None:
  content_hash = Hash.from_base32(narinfo_field('CA').rsplit(':', 1)[-1])
  path = fixed_output_path('hello-2.12.3.tar.gz', content_hash)
  assert path.store_dir == DEFAULT_STORE_DIR
  assert str(path) == (
    '/sods/store/mdlzlj7jrx46s46a2n99lw9rncw68hz5-hello-2.12.3.tar.gz'
  )


def test_recursive_fixed_outputs_use_the_source_type() -> None:
  nar_hash = sha256(b'pretend NAR')
  recursive = fixed_output_path('src', nar_hash, recursive=True)
  assert recursive == source_path('src', nar_hash)
  assert recursive.name == 'src'


def test_flat_fixed_outputs_reject_references() -> None:
  with pytest.raises(ValueError):
    fixed_output_path('src', sha256(b'x'), references=[StorePath(ZERO_HASH, 'dep')])


def test_parse_round_trips() -> None:
  path = StorePath(ZERO_HASH, 'hello-2.12.3')
  assert StorePath.parse(str(path)) == path
  assert str(path) == f'{DEFAULT_STORE_DIR}/{ZERO_HASH}-hello-2.12.3'


def test_output_names_follow_nix() -> None:
  drv_hash = sha256(b'derivation')
  assert output_path_name('hello-2.12.3', 'out') == 'hello-2.12.3'
  assert output_path_name('hello-2.12.3', 'bin') == 'hello-2.12.3-bin'
  assert output_path('out', drv_hash, 'hello-2.12.3').name == 'hello-2.12.3'
  assert output_path('bin', drv_hash, 'hello-2.12.3').name == 'hello-2.12.3-bin'


def test_text_paths_carry_references_in_their_type() -> None:
  reference = StorePath(ZERO_HASH, 'dep')
  path = text_path('config', sha256(b'data'), [reference])
  without_reference = text_path('config', sha256(b'data'))
  assert path != without_reference


def test_invalid_paths_are_rejected() -> None:
  with pytest.raises(InvalidStorePath):
    StorePath('0' * 31, 'short-hash')
  with pytest.raises(InvalidStorePath):
    StorePath('!' * 32, 'bad-hash')
  with pytest.raises(InvalidStorePath):
    StorePath(ZERO_HASH, 'bad/name')
  with pytest.raises(InvalidStorePath):
    StorePath(ZERO_HASH, '')
  with pytest.raises(InvalidStorePath):
    make_store_path('text', sha256(b'x'), 'name', store_dir='/no/trailing/')
  with pytest.raises(InvalidStorePath):
    StorePath.parse('/nix/store/not-a-store-path')


@pytest.mark.parametrize(
  ('candidate', 'expected'),
  [
    ('/sods/store', True),
    ('/nix/store', True),
    ('/', False),
    ('//store', False),
    ('/sods//store', False),
    ('/sods/../store', False),
    ('/sods/./store', False),
    ('/sods/store/', False),
    ('sods/store', False),
    ('/sods/store with space', False),
  ],
)
def test_store_directory_validation(candidate: str, expected: bool) -> None:
  assert valid_store_dir(candidate) is expected


def test_traversing_store_directories_are_rejected_by_store_paths() -> None:
  with pytest.raises(InvalidStorePath):
    StorePath(ZERO_HASH, 'name', '/sods/../store')
  with pytest.raises(InvalidStorePath):
    StorePath(ZERO_HASH, 'name', '//store')
