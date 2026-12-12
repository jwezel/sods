'''C4 comparison harness tests with a fake Guix executable.'''

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.c4 import C4Error, compare, guix_output_path
from sods.core.hashing import sha256
from sods.cli.main import main
from sods.store.nar import dump_path
from sods.store.store import LocalStore


def _fake_guix(tmp_path: Path) -> Path:
  script = tmp_path / 'guix'
  script.write_text(
    '#!/bin/sh\n'
    'case "$1" in\n'
    '  build) printf \'%s\\n\' "$FAKE_GUIX_OUTPUT" ;;\n'
    '  hash) printf \'%s\\n\' "$FAKE_GUIX_HASH" ;;\n'
    '  *) exit 1 ;;\n'
    'esac\n'
  )
  script.chmod(0o755)
  return script


def _sods_path(tmp_path: Path) -> Path:
  source = tmp_path / 'out'
  source.mkdir()
  (source / 'hello.txt').write_text('hello\n')
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    path = store.add_path_to_store('hello-demo', source, recursive=True)
  return Path(path.path)


def test_c4_compare_matches_guix(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  sods_path = _sods_path(tmp_path)
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', str(sods_path))
  monkeypatch.setenv('FAKE_GUIX_HASH', sha256(dump_path(sods_path)).base32())
  result = compare(str(fake), 'hello', sods_path)
  assert result.equal is True
  assert result.sod_hash == result.guix_hash


def test_c4_compare_detects_a_different_nar(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  sods_path = _sods_path(tmp_path)
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', str(sods_path))
  monkeypatch.setenv('FAKE_GUIX_HASH', sha256(b'not a matching nar\n').base32())
  result = compare(str(fake), 'hello', sods_path)
  assert result.equal is False


def test_c4_cli_reports_the_comparison(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  sods_path = _sods_path(tmp_path)
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', str(sods_path))
  monkeypatch.setenv('FAKE_GUIX_HASH', sha256(dump_path(sods_path)).base32())
  assert (
    main(
      [
        'c4',
        'compare',
        '--package',
        'hello',
        '--path',
        str(sods_path),
        '--guix',
        str(fake),
        '--json',
      ]
    )
    == 0
  )
  payload = json.loads(capsys.readouterr().out)
  assert payload['equal'] is True
  assert payload['sod_hash'] == payload['guix_hash']


def test_guix_output_path_prefers_the_primary_output(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  from sods.c4 import guix_output_path

  fake = _fake_guix(tmp_path)
  monkeypatch.setenv(
    'FAKE_GUIX_OUTPUT', '/gnu/store/out-package\n/gnu/store/out-package-static\n'
  )
  assert guix_output_path(str(fake), 'zlib') == '/gnu/store/out-package'


def test_guix_output_path_selects_a_named_output(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv(
    'FAKE_GUIX_OUTPUT', '/gnu/store/out-package\n/gnu/store/out-package-static\n'
  )
  assert guix_output_path(str(fake), 'zlib', output='static') == (
    '/gnu/store/out-package-static'
  )


def test_guix_nar_hash_parses_nix_base32(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  from sods.c4 import guix_nar_hash

  fake = _fake_guix(tmp_path)
  expected = sha256(b'some nar\n')
  monkeypatch.setenv('FAKE_GUIX_HASH', expected.base32())
  assert guix_nar_hash(str(fake), '/gnu/store/out-package') == expected


def test_c4_cli_compares_a_named_output(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  sods_path = _sods_path(tmp_path)
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', f'{sods_path}\n{sods_path}-static\n')
  monkeypatch.setenv('FAKE_GUIX_HASH', sha256(dump_path(sods_path)).base32())
  assert (
    main(
      [
        'c4',
        'compare',
        '--package',
        'zlib',
        '--output',
        'static',
        '--path',
        str(sods_path),
        '--guix',
        str(fake),
        '--json',
      ]
    )
    == 0
  )
  payload = json.loads(capsys.readouterr().out)
  assert payload['output'] == 'static'
  assert payload['guix_path'].endswith('-static')


def test_c4_requires_guix(tmp_path: Path) -> None:
  sods_path = _sods_path(tmp_path)
  with pytest.raises(C4Error, match='not installed'):
    compare(str(tmp_path / 'missing-guix'), 'hello', sods_path)
