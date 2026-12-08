from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from sods.core.hashing import Hash
from sods.pkgs import hello, python_attrs, sqlite, zlib
from sods.pkgs.package import Package

FIXTURES = Path(__file__).parents[1] / 'fixtures' / 'guix'

PACKAGES: dict[str, Package] = {
  'hello': hello,
  'zlib': zlib,
  'sqlite': sqlite,
  'python-attrs': python_attrs,
}
EXPECTED_PHASES = {
  'hello': ('unpack', 'configure', 'build', 'check', 'install'),
  'zlib': ('unpack', 'configure', 'build', 'check', 'install'),
  'sqlite': ('unpack', 'configure', 'build', 'check', 'install'),
  'python-attrs': ('unpack', 'build'),
}


def fixture(name: str) -> dict[str, Any]:
  return json.loads((FIXTURES / f'{name}.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('name', sorted(PACKAGES))
def test_c0_metadata_matches_the_guix_fixture(name: str) -> None:
  package = PACKAGES[name]
  metadata = fixture(name)
  assert package.name == metadata['name']
  assert package.version == metadata['version']
  assert package.source is not None
  assert package.source.sha256 == Hash.from_base32(metadata['source']['sha256_base32'])
  assert package.build_system.name == metadata['build_system']
  assert package.impure_host_toolchain is True


@pytest.mark.parametrize('name', sorted(PACKAGES))
def test_c1_phase_names_are_the_expected_contract(name: str) -> None:
  package = PACKAGES[name]
  assert package.effective_phases.names() == EXPECTED_PHASES[name]


def test_sqlite_configure_flags_match_the_transcription() -> None:
  assert [flag.value for flag in sqlite.configure_flags] == [
    'CFLAGS=-O2 -g -DSQLITE_SECURE_DELETE -DSQLITE_ENABLE_FTS3 '
    '-DSQLITE_ENABLE_UNLOCK_NOTIFY -DSQLITE_ENABLE_COLUMN_METADATA'
  ]
