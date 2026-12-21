'''Tests for ``sods init`` and ``sods doctor``.'''

from __future__ import annotations

from pathlib import Path

import pytest

from sods.cli.main import main
from sods.config import load_config
from sods.store import layout


def test_init_creates_store_state_and_database(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  store_dir = tmp_path / 'store'
  state_dir = tmp_path / 'state'
  assert (
    main(
      [
        'init',
        '--store-dir',
        str(store_dir),
        '--state-dir',
        str(state_dir),
      ]
    )
    == 0
  )
  output = capsys.readouterr().out
  assert f'store: {store_dir}' in output
  assert f'state: {state_dir}' in output
  assert store_dir.is_dir()
  assert (state_dir / 'db' / 'db.sqlite').is_file()
  assert (state_dir / 'log').is_dir()
  assert (state_dir / 'profiles').is_dir()


def test_init_rootless_writes_config_and_creates_dirs(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  home = tmp_path / 'home'
  home.mkdir()
  monkeypatch.setenv('HOME', str(home))
  monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
  monkeypatch.delenv('SODS_CONFIG', raising=False)
  monkeypatch.delenv('SODS_STORE', raising=False)
  monkeypatch.delenv('SODS_STATE_DIR', raising=False)
  monkeypatch.delenv('XDG_DATA_HOME', raising=False)
  assert main(['init', '--rootless']) == 0
  config = load_config()
  expected_store = home / '.local' / 'share' / 'sods' / 'store'
  expected_state = home / '.local' / 'var' / 'sods'
  assert config.store_dir == str(expected_store)
  assert config.state_dir == str(expected_state)
  assert expected_store.is_dir()
  assert (expected_state / 'db' / 'db.sqlite').is_file()
  assert layout.default_store_dir() == str(expected_store)
  assert layout.default_state_dir() == expected_state


def test_init_can_save_explicit_paths_to_a_config_file(
  tmp_path: Path,
) -> None:
  config_path = tmp_path / 'etc' / 'sods.toml'
  assert (
    main(
      [
        'init',
        '--store-dir',
        str(tmp_path / 'store'),
        '--state-dir',
        str(tmp_path / 'state'),
        '--write-config',
        '--config',
        str(config_path),
      ]
    )
    == 0
  )
  config = load_config(config_path)
  assert config.store_dir == str(tmp_path / 'store')
  assert config.state_dir == str(tmp_path / 'state')


def test_doctor_reports_a_healthy_installation(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  import subprocess

  store_dir = tmp_path / 'store'
  state_dir = tmp_path / 'state'
  assert (
    main(['init', '--store-dir', str(store_dir), '--state-dir', str(state_dir)]) == 0
  )
  capsys.readouterr()
  monkeypatch.setattr('sods.cli.doctor.shutil.which', lambda name: '/usr/bin/bwrap')
  monkeypatch.setattr(
    'sods.cli.doctor.subprocess.run',
    lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, b'', b''),
  )
  monkeypatch.setenv('SODS_CONFIG', str(tmp_path / 'missing.toml'))
  assert (
    main(['doctor', '--store-dir', str(store_dir), '--state-dir', str(state_dir)]) == 0
  )
  output = capsys.readouterr().out
  assert 'python: ok' in output
  assert 'bwrap: ok' in output
  assert f'store {store_dir}: ok' in output
  assert f'state {state_dir}: ok' in output


def test_doctor_fails_when_bwrap_or_store_is_missing(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  monkeypatch.setattr('sods.cli.doctor.shutil.which', lambda name: None)
  monkeypatch.setenv('SODS_CONFIG', str(tmp_path / 'missing.toml'))
  assert (
    main(
      [
        'doctor',
        '--store-dir',
        str(tmp_path / 'missing-store'),
        '--state-dir',
        str(tmp_path / 'missing-state'),
      ]
    )
    == 1
  )
  output = capsys.readouterr().out
  assert 'bwrap: missing' in output
  assert 'missing-store' in output
  assert 'sods init' in output
