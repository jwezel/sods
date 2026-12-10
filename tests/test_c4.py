'''C4 comparison harness tests with a fake Guix executable.'''

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.c4 import C4Error, compare
from sods.cli.main import main
from sods.store.nar import dump_path
from sods.store.store import LocalStore


def _fake_guix(tmp_path: Path) -> Path:
  script = tmp_path / 'guix'
  script.write_text(
    '#!/bin/sh\n'
    'case "$1" in\n'
    '  build) printf \'%s\\n\' "$FAKE_GUIX_OUTPUT" ;;\n'
    '  archive) exec cat "$FAKE_GUIX_NAR" ;;\n'
    '  *) exit 1 ;;\n'
    'esac\n'
  )
  script.chmod(0o755)
  return script


def _sods_path(tmp_path: Path) -> tuple[Path, Path]:
  source = tmp_path / 'out'
  source.mkdir()
  (source / 'hello.txt').write_text('hello\n')
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    path = store.add_path_to_store('hello-demo', source, recursive=True)
  return Path(path.path), tmp_path / 'fixture.nar'


def test_c4_compare_matches_guix(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  sods_path, nar_file = _sods_path(tmp_path)
  nar_file.write_bytes(dump_path(sods_path))
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', str(sods_path))
  monkeypatch.setenv('FAKE_GUIX_NAR', str(nar_file))
  result = compare(str(fake), 'hello', sods_path)
  assert result.equal is True
  assert result.sod_hash == result.guix_hash


def test_c4_compare_detects_a_different_nar(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  sods_path, nar_file = _sods_path(tmp_path)
  nar_file.write_bytes(b'not a matching nar\n')
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', str(sods_path))
  monkeypatch.setenv('FAKE_GUIX_NAR', str(nar_file))
  result = compare(str(fake), 'hello', sods_path)
  assert result.equal is False


def test_c4_cli_reports_the_comparison(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  sods_path, nar_file = _sods_path(tmp_path)
  nar_file.write_bytes(dump_path(sods_path))
  fake = _fake_guix(tmp_path)
  monkeypatch.setenv('FAKE_GUIX_OUTPUT', str(sods_path))
  monkeypatch.setenv('FAKE_GUIX_NAR', str(nar_file))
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


def test_c4_requires_guix(tmp_path: Path) -> None:
  sods_path, _ = _sods_path(tmp_path)
  with pytest.raises(C4Error, match='not installed'):
    compare(str(tmp_path / 'missing-guix'), 'hello', sods_path)
