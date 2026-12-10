from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import sha256
from sods.importers.git import (
  default_package_name,
  fetch_git,
  package_from_revision,
  render_package,
)
from sods.lang.plan import ensure_origin
from sods.store.nar import dump_path
from sods.store.store import LocalStore

pytestmark = pytest.mark.skipif(shutil.which('git') is None, reason='git is required')


def _repository(tmp_path: Path) -> Path:
  repo = tmp_path / 'repo'
  repo.mkdir()
  subprocess.run(['git', 'init', '--quiet', str(repo)], check=True)
  subprocess.run(
    ['git', '-C', str(repo), 'config', 'user.email', 'test@example.test'],
    check=True,
  )
  subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
  (repo / 'README').write_text('hello\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', 'README'], check=True)
  subprocess.run(
    ['git', '-C', str(repo), 'commit', '--quiet', '-m', 'initial'], check=True
  )
  return repo


def test_fetch_git_hashes_the_checkout(tmp_path: Path) -> None:
  repo = _repository(tmp_path)
  revision = fetch_git(str(repo), name='git-demo', version='1.0')
  assert len(revision.commit) == 40
  assert revision.version == '1.0'
  expected = tmp_path / 'expected'
  shutil.copytree(repo, expected, ignore=shutil.ignore_patterns('.git'))
  assert revision.sha256 == sha256(dump_path(expected))


def test_git_package_and_render(tmp_path: Path) -> None:
  repo = _repository(tmp_path)
  revision = fetch_git(str(repo), name='git-demo')
  value = package_from_revision(revision)
  assert value.name == 'git-demo'
  assert value.version == revision.commit[:12]
  assert value.source is not None
  assert value.source.method == 'git-fetch'
  assert value.source.commit == revision.commit
  assert value.source.recursive
  assert value.source.directory
  assert value.build_system.name == 'copy-build-system'
  text = render_package(value)
  assert 'git_demo = package(' in text
  assert "method='git-fetch'" in text
  assert 'commit=' in text
  assert default_package_name('https://github.com/example/Thing.git') == 'thing'


def test_ensure_origin_checks_out_a_commit_hash(tmp_path: Path) -> None:
  repo = _repository(tmp_path)
  revision = fetch_git(str(repo), name='git-demo', version='1.0')
  value = package_from_revision(revision)
  assert value.source is not None
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    path = ensure_origin(store, value.source)
    assert store.is_valid_path(path)
    assert (Path(path.path) / 'README').read_text() == 'hello\n'
    assert store.verify() == ()


def test_cli_uses_a_local_repository(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = _repository(tmp_path)
  assert (
    main(
      [
        'import',
        'git',
        str(repo),
        '--name',
        'git-demo',
        '--version',
        '1.0',
        '--json',
      ]
    )
    == 0
  )
  data = json.loads(capsys.readouterr().out)
  assert data['package'] == 'git-demo'
  assert data['version'] == '1.0'
  assert data['method'] == 'git-fetch'
  assert len(str(data['commit'])) == 40
  assert len(str(data['sha256_hex'])) == 64
