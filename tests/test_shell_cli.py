from __future__ import annotations

from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.values import Map
from sods.profile.manifest import Manifest, ManifestEntry
from sods.profile.profile import ProfileManager, create_generation
from sods.store.store import LocalStore


@pytest.fixture
def store(tmp_path: Path):
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def _profile(store: LocalStore, tmp_path: Path) -> ProfileManager:
  source = tmp_path / 'pkg'
  (source / 'bin').mkdir(parents=True)
  tool = source / 'bin' / 'tool'
  tool.write_text('#!/bin/sh\necho tool\n', encoding='utf-8')
  tool.chmod(0o755)
  output = store.add_path_to_store('demo-1.0', source, recursive=True)
  manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  create_generation(manager, store, manifest)
  return manager


def _arguments(store: LocalStore, tmp_path: Path) -> list[str]:
  return [
    '--store-dir',
    store.store_dir,
    '--state-dir',
    str(tmp_path / 'state'),
    '--profile',
    'test',
  ]


def test_shell_command_uses_the_profile(
  store: LocalStore, tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
  manager = _profile(store, tmp_path)
  assert (
    main(
      [
        'shell',
        *_arguments(store, tmp_path),
        '--command',
        'echo "$SODS_PROFILE"; tool',
      ]
    )
    == 0
  )
  output = capfd.readouterr().out
  current = manager.current()
  assert current is not None
  assert str(current[2]) in output
  assert 'tool' in output.splitlines()


def test_shell_returns_the_command_status(store: LocalStore, tmp_path: Path) -> None:
  _profile(store, tmp_path)
  assert main(['shell', *_arguments(store, tmp_path), '--command', 'exit 7']) == 7


def test_shell_without_a_profile_fails(
  store: LocalStore, tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
  assert (
    main(
      [
        'shell',
        '--store-dir',
        store.store_dir,
        '--state-dir',
        str(tmp_path / 'empty'),
        '--profile',
        'missing',
        '--command',
        'true',
      ]
    )
    == 1
  )
  assert 'no current generation' in capfd.readouterr().err


def test_repl_command_uses_the_profile_environment(
  store: LocalStore, tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
  _profile(store, tmp_path)
  assert (
    main(
      [
        'repl',
        *_arguments(store, tmp_path),
        '--command',
        'import os; print(os.environ["SODS_PROFILE"]); print(1 + 1)',
      ]
    )
    == 0
  )
  output = capfd.readouterr().out
  assert '2' in output.splitlines()
  assert str(tmp_path / 'store') in output
