'''Tests for tools/nix_import_all.py.'''

from __future__ import annotations

import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parents[1]
REV = 'a' * 40
OLD_REV = 'c' * 40
SHA = 'b' * 64


def _load_tool() -> ModuleType:
  path = ROOT / 'tools' / 'nix_import_all.py'
  spec = importlib.util.spec_from_file_location('nix_import_all_tool', path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules['nix_import_all_tool'] = module
  spec.loader.exec_module(module)
  return module


def _payload(name: str, build_system: str = 'gnu') -> dict[str, object]:
  return {
    'attr': name,
    'name': f'{name}-1.0',
    'pname': name,
    'version': '1.0',
    'description': 'Demo package',
    'homepage': 'https://example.test/demo',
    'license': 'MIT',
    'buildSystem': build_system,
    'outputs': ['out'],
    'source': {
      'name': f'{name}-1.0.tar.gz',
      'url': f'https://example.test/{name}-1.0.tar.gz',
      'urls': [],
      'sha256': SHA,
      'outputHashMode': 'flat',
      'rev': '',
    },
  }


def _metadata_dir(tmp_path: Path, payloads: dict[str, dict[str, object]]) -> Path:
  directory = tmp_path / 'metadata'
  directory.mkdir()
  for name, value in payloads.items():
    (directory / f'{name}.json').write_text(json.dumps(value), encoding='utf-8')
  return directory


def test_pending_attrs_skips_imported_and_current_revision_queue_entries(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  imports = repo / 'imports' / 'nix'
  queue = repo / 'imports' / 'queue' / 'nix'
  imports.mkdir(parents=True)
  queue.mkdir(parents=True)
  (imports / 'imported.json').write_text(
    json.dumps(
      {
        'demo': {
          'attr': 'demo',
          'module': 'nix_demo',
          'variable': 'nix_demo',
          'nixpkgs_rev': REV,
          'aliases': ['_86Box'],
        }
      }
    ),
    encoding='utf-8',
  )
  (queue / 'bad.json').write_text(
    json.dumps(
      {'attr': 'bad', 'nixpkgs_rev': REV, 'status': 'needs-triage', 'error': 'x'}
    ),
    encoding='utf-8',
  )
  (queue / 'old.json').write_text(
    json.dumps(
      {'attr': 'old', 'nixpkgs_rev': OLD_REV, 'status': 'needs-triage', 'error': 'x'}
    ),
    encoding='utf-8',
  )
  (queue / 'corrupt.json').write_text('{not json', encoding='utf-8')
  assert tool.pending_attrs(  # type: ignore[attr-defined]
    repo, ['demo', '_86Box', 'bad', 'old', 'corrupt', 'new'], REV
  ) == ['old', 'corrupt', 'new']


def test_run_all_processes_batches_and_resumes(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _metadata_dir(
    tmp_path,
    {'demo': _payload('demo'), 'bad': _payload('bad', build_system='waf')},
  )
  output = io.StringIO()
  assert (
    tool.run_all(  # type: ignore[attr-defined]
      repo,
      REV,
      ['demo', 'bad'],
      batch_size=1,
      max_batches=1,
      metadata_dir=metadata,
      out=output,
    )
    == 0
  )
  text = output.getvalue()
  assert 'nix-import-all: 2 candidates, 2 pending' in text
  assert 'nix-import-all: batch 1: 1 imported, 0 queued (1 remaining)' in text
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert 'demo' in manifest
  assert not (repo / 'imports/queue/nix/bad.json').exists()
  assert tool.pending_attrs(repo, ['demo', 'bad'], REV) == ['bad']  # type: ignore[attr-defined]

  output = io.StringIO()
  assert (
    tool.run_all(  # type: ignore[attr-defined]
      repo,
      REV,
      ['demo', 'bad'],
      batch_size=1,
      metadata_dir=metadata,
      out=output,
    )
    == 0
  )
  text = output.getvalue()
  assert 'nix-import-all: 2 candidates, 1 pending' in text
  assert 'nix-import-all: batch 1: 0 imported, 1 queued (0 remaining)' in text
  assert 'nix-import-all: all candidates processed' in text
  assert (repo / 'imports/queue/nix/bad.json').is_file()


def test_run_all_writes_to_output_repo(tmp_path: Path) -> None:
  tool = _load_tool()
  code_repo = tmp_path / 'code'
  output_repo = tmp_path / 'output'
  code_repo.mkdir()
  output_repo.mkdir()
  metadata = _metadata_dir(tmp_path, {'demo': _payload('demo')})
  assert (
    tool.run_all(  # type: ignore[attr-defined]
      code_repo,
      REV,
      ['demo'],
      batch_size=1,
      output_repo=output_repo,
      metadata_dir=metadata,
      out=io.StringIO(),
    )
    == 0
  )
  assert (output_repo / 'src/sods_packages/imported/nix_demo.py').is_file()
  assert (output_repo / 'imports/nix/imported.json').is_file()
  assert not (code_repo / 'src/sods_packages').exists()


def test_git_publisher_commits_and_pushes_to_a_bare_remote(
  tmp_path: Path,
) -> None:
  if shutil.which('git') is None:
    pytest.skip('git is required')
  tool = _load_tool()
  remote = tmp_path / 'remote.git'
  repo = tmp_path / 'repo'
  subprocess.run(
    ['git', 'init', '--bare', '--initial-branch=main', str(remote)], check=True
  )
  subprocess.run(['git', 'clone', str(remote), str(repo)], check=True)
  subprocess.run(
    ['git', '-C', str(repo), 'config', 'user.email', 'test@example.test'], check=True
  )
  subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
  (repo / 'README').write_text('hello\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', 'README'], check=True)
  subprocess.run(['git', '-C', str(repo), 'commit', '-m', 'initial'], check=True)
  subprocess.run(['git', '-C', str(repo), 'push', '-u', 'origin', 'main'], check=True)
  files = repo / 'imports' / 'nix'
  files.mkdir(parents=True)
  (files / 'imported.json').write_text('{}\n', encoding='utf-8')
  modules = repo / 'src' / 'sods_packages' / 'imported'
  modules.mkdir(parents=True)
  (modules / 'nix_demo.py').write_text('DEMO = 1\n', encoding='utf-8')
  publisher = tool.GitPublisher(repo)  # type: ignore[attr-defined]
  assert publisher.publish('test batch') is True
  log = subprocess.run(
    ['git', '--git-dir', str(remote), 'log', '-1', '--format=%s', 'main'],
    capture_output=True,
    text=True,
    check=True,
  )
  assert log.stdout.strip() == 'test batch'
  tree = subprocess.run(
    ['git', '--git-dir', str(remote), 'ls-tree', '-r', '--name-only', 'main'],
    capture_output=True,
    text=True,
    check=True,
  )
  assert 'imports/nix/imported.json' in tree.stdout.splitlines()
  assert 'src/sods_packages/imported/nix_demo.py' in tree.stdout.splitlines()
  assert publisher.publish('no changes') is False


def test_git_publisher_recovers_from_conflicted_pull(tmp_path: Path) -> None:
  if shutil.which('git') is None:
    pytest.skip('git is required')
  tool = _load_tool()
  remote = tmp_path / 'remote.git'
  repo = tmp_path / 'repo'
  other = tmp_path / 'other'
  subprocess.run(
    ['git', 'init', '--bare', '--initial-branch=main', str(remote)], check=True
  )
  subprocess.run(['git', 'clone', str(remote), str(repo)], check=True)
  for target in (repo,):
    subprocess.run(
      ['git', '-C', str(target), 'config', 'user.email', 'test@example.test'],
      check=True,
    )
    subprocess.run(
      ['git', '-C', str(target), 'config', 'user.name', 'Test'], check=True
    )
  manifest = repo / 'imports' / 'nix' / 'imported.json'
  manifest.parent.mkdir(parents=True)
  manifest.write_text('{\n  "a": 1\n}\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', 'imports'], check=True)
  subprocess.run(['git', '-C', str(repo), 'commit', '-m', 'initial'], check=True)
  subprocess.run(['git', '-C', str(repo), 'push', '-u', 'origin', 'main'], check=True)
  subprocess.run(['git', 'clone', str(remote), str(other)], check=True)
  for target in (other,):
    subprocess.run(
      ['git', '-C', str(target), 'config', 'user.email', 'test@example.test'],
      check=True,
    )
    subprocess.run(
      ['git', '-C', str(target), 'config', 'user.name', 'Test'], check=True
    )
  (other / 'imports/nix/imported.json').write_text('{\n  "a": 2\n}\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(other), 'add', 'imports'], check=True)
  subprocess.run(['git', '-C', str(other), 'commit', '-m', 'upstream'], check=True)
  subprocess.run(['git', '-C', str(other), 'push', 'origin', 'main'], check=True)
  manifest.write_text('{\n  "a": 3\n}\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', 'imports'], check=True)
  subprocess.run(['git', '-C', str(repo), 'commit', '-m', 'local'], check=True)
  publisher = tool.GitPublisher(repo)  # type: ignore[attr-defined]
  with pytest.raises(RuntimeError, match='git pull failed'):
    publisher.pull_rebase()
  status = subprocess.run(
    ['git', '-C', str(repo), 'status', '--porcelain'],
    capture_output=True,
    text=True,
    check=True,
  )
  assert status.stdout == ''
  head = subprocess.run(
    ['git', '-C', str(repo), 'rev-parse', 'HEAD'],
    capture_output=True,
    text=True,
    check=True,
  ).stdout.strip()
  upstream = subprocess.run(
    ['git', '-C', str(other), 'rev-parse', 'HEAD'],
    capture_output=True,
    text=True,
    check=True,
  ).stdout.strip()
  assert head == upstream
