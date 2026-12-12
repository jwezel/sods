'''Offline tests for the pinned Guix bootstrap seed.'''

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from sods.bootstrap import (
  BootstrapError,
  BootstrapSeed,
  GUIX_COMMIT,
  bootstrap_sources,
)
from sods.bootstrap.manifest import SeedEntry, load_seed, verify_seed, write_seed
from sods.cli.main import main
from sods.core.hashing import sha256
from sods.store.nar import dump_path
from sods.lang.plan import ensure_origin
from sods.pkgs.bootstrap import (
  BOOTSTRAP_PACKAGES,
  bootstrap_bash,
  bootstrap_binaries,
)
from sods.pkgs.origin import Origin
from sods.pkgs.phases import Shell
from sods.store.store import LocalStore


def _tarball(path: Path, name: str, payload: bytes) -> None:
  with tarfile.open(path, 'w:xz') as archive:
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    archive.addfile(info, io.BytesIO(payload))


def test_sources_offer_substitute_nars() -> None:
  for source in bootstrap_sources():
    urls = source.origin().nar_urls
    assert len(urls) == 1
    assert urls[0].startswith('https://bordeaux.guix.gnu.org/nar/lzip/')


def test_sources_are_pinned_to_guix() -> None:
  assert GUIX_COMMIT == '9c91d4c7849d4436b08ac07b28ad185cbd53575c'
  sources = bootstrap_sources()
  assert [source.name for source in sources] == [
    'bootstrap-binaries',
    'bootstrap-bash',
    'bootstrap-mkdir',
    'bootstrap-tar',
    'bootstrap-xz',
    'bootstrap-linux-headers',
    'bootstrap-binutils',
    'bootstrap-glibc',
    'bootstrap-gcc',
  ]
  for source in sources:
    assert source.hash().base32() == source.sha256
    assert source.filename in source.path
    if source.kind == 'executable':
      assert all(source.path in url for url in source.urls())
    else:
      assert all(url.endswith(source.path) for url in source.urls())
    assert source.origin().sha256 == source.hash()


def test_manifest_round_trip(tmp_path: Path) -> None:
  seed = BootstrapSeed.from_sources(bootstrap_sources())
  assert seed.version == 1
  assert len(seed.entries) == 9
  assert (
    seed.entry('bootstrap-gcc').sha256.base32()
    == '17ga4m6195n4fnbzdkmik834znkhs53nkypp6557pl1ps7dgqbls'
  )
  path = write_seed(tmp_path, seed)
  assert path == tmp_path / 'seed.json'
  assert load_seed(tmp_path) == seed
  assert BootstrapSeed.from_json(seed.to_json()) == seed


def test_verify_seed_checks_every_file(tmp_path: Path) -> None:
  archive = tmp_path / 'tiny.tar.xz'
  _tarball(archive, 'payload.txt', b'hello')
  data = archive.read_bytes()
  seed = BootstrapSeed(
    1,
    (
      SeedEntry(
        'tiny',
        '1',
        'https://example.invalid/tiny.tar.xz',
        sha256(data),
        archive.name,
      ),
    ),
  )
  write_seed(tmp_path, seed)
  assert verify_seed(tmp_path) == ('tiny',)
  archive.write_bytes(b'tampered')
  with pytest.raises(BootstrapError, match='hash mismatch'):
    verify_seed(tmp_path)


def test_manifest_rejects_duplicate_names() -> None:
  entry = SeedEntry(
    'same',
    '1',
    'https://example.invalid/a',
    sha256(b'a'),
    'a.tar.xz',
  )
  with pytest.raises(BootstrapError, match='duplicate'):
    BootstrapSeed.from_json(
      '{"version": 1, "entries": ['
      '{"name": "same", "version": "1", "url": "u", "sha256": "'
      + entry.sha256.base32()
      + '", "filename": "a.tar.xz"},'
      '{"name": "same", "version": "1", "url": "u", "sha256": "'
      + entry.sha256.base32()
      + '", "filename": "b.tar.xz"}]}'
    )


def test_origin_falls_back_to_the_next_mirror(tmp_path: Path) -> None:
  source = tmp_path / 'seed.bin'
  source.write_bytes(b'payload')
  origin = Origin(
    name='mirror-test',
    sha256=sha256(b'payload'),
    urls=(
      (tmp_path / 'missing.bin').as_uri(),
      source.as_uri(),
    ),
  )
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    path = ensure_origin(store, origin)
    assert Path(path.path).read_bytes() == b'payload'


def test_unpack_cli_extracts_a_tarball(tmp_path: Path) -> None:
  archive = tmp_path / 'tiny.tar.xz'
  _tarball(archive, 'payload.txt', b'hello')
  output = tmp_path / 'out'
  assert (
    main(
      [
        'bootstrap',
        'unpack',
        '--name',
        'bootstrap-binaries',
        '--source',
        str(archive),
        '--output',
        str(output),
      ]
    )
    == 0
  )
  assert (output / 'payload.txt').read_bytes() == b'hello'


def test_bootstrap_list_shows_the_seed(capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['bootstrap', 'list']) == 0
  output = capsys.readouterr().out
  assert 'bootstrap-binaries 20131110' in output
  assert 'bootstrap-gcc 4.8.2' in output


def test_bootstrap_packages_use_the_seeded_toolchain() -> None:
  assert bootstrap_binaries.impure_host_toolchain is False
  assert bootstrap_binaries.builder is bootstrap_bash
  for package in BOOTSTRAP_PACKAGES[1:]:
    assert package.impure_host_toolchain is False
    assert package.builder == bootstrap_binaries
    assert package.source is not None
  gcc = next(
    package for package in BOOTSTRAP_PACKAGES if package.name == 'bootstrap-gcc'
  )
  scripts = '\n'.join(
    step.script.value
    for phase in gcc.effective_phases.items
    for step in phase.steps
    if isinstance(step, Shell)
  )
  assert '-dynamic-linker' in scripts
  assert 'bootstrap-glibc' in scripts


def test_executable_seed_round_trip(tmp_path: Path) -> None:
  tool = tmp_path / 'tool'
  tool.write_bytes(b'#!/bin/sh\necho hi\n')
  tool.chmod(0o755)
  digest = sha256(dump_path(tool))
  seed = BootstrapSeed(
    1,
    (
      SeedEntry(
        'tool', '1', 'https://example.invalid/tool', digest, 'tool', 'executable'
      ),
    ),
  )
  write_seed(tmp_path, seed)
  assert verify_seed(tmp_path) == ('tool',)


def test_executable_origin_keeps_the_mode(tmp_path: Path) -> None:
  tool = tmp_path / 'tool'
  tool.write_bytes(b'#!/bin/sh\necho hi\n')
  tool.chmod(0o755)
  digest = sha256(dump_path(tool))
  origin = Origin(
    name='tool',
    sha256=digest,
    urls=(tool.as_uri(),),
    recursive=True,
    executable=True,
  )
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    path = ensure_origin(store, origin)
    target = Path(path.path)
    assert target.read_bytes() == tool.read_bytes()
    assert target.stat().st_mode & 0o111
    assert sha256(dump_path(target)) == digest
