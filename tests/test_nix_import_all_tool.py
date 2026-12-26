'''Tests for tools/nix_import_all.py.'''

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any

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


def test_pending_attrs_skips_canonical_name_of_queued_alias(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  imports = repo / 'imports' / 'nix'
  queue = repo / 'imports' / 'queue' / 'nix'
  imports.mkdir(parents=True)
  queue.mkdir(parents=True)
  (imports / 'imported.json').write_text('{}', encoding='utf-8')
  (queue / 'citrix_workspace.json').write_text(
    json.dumps(
      {
        'attr': 'citrix_workspace',
        'nixpkgs_rev': REV,
        'status': 'source-unavailable',
        'error': 'citrix-workspace: source has no fetchable URL',
        'metadata': {'attr': 'citrix-workspace', 'aliasOf': 'citrix-workspace'},
      }
    ),
    encoding='utf-8',
  )
  # The alias and its canonical attribute share one queue file; neither may be
  # pending or the worker re-evaluates one of them on every batch.
  assert tool.pending_attrs(  # type: ignore[attr-defined]
    repo, ['citrix-workspace', 'citrix_workspace', 'citrix'], REV
  ) == ['citrix']


def test_pending_attrs_requeues_already_queued_after_canonical_resolved(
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
        'bolt': {
          'attr': 'bolt',
          'module': 'nix_bolt',
          'variable': 'nix_bolt',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  # The canonical attribute imported, so its sibling's parked failure cause
  # may be gone; it must become pending again instead of staying dropped.
  (queue / 'bolt_20.json').write_text(
    json.dumps(
      {
        'attr': 'bolt_20',
        'nixpkgs_rev': REV,
        'status': 'already-queued',
        'error': 'bolt: already queued for triage as bolt',
        'canonical': 'bolt',
      }
    ),
    encoding='utf-8',
  )
  assert tool.pending_attrs(  # type: ignore[attr-defined]
    repo, ['bolt', 'bolt_20', 'bolt_21'], REV
  ) == ['bolt_20', 'bolt_21']


def test_pending_attrs_skips_already_queued_while_canonical_in_triage(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  imports = repo / 'imports' / 'nix'
  queue = repo / 'imports' / 'queue' / 'nix'
  imports.mkdir(parents=True)
  queue.mkdir(parents=True)
  (imports / 'imported.json').write_text('{}', encoding='utf-8')
  (queue / 'citrix_workspace.json').write_text(
    json.dumps(
      {
        'attr': 'citrix_workspace',
        'nixpkgs_rev': REV,
        'status': 'needs-triage',
        'error': 'citrix-workspace: source has no fetchable URL',
      }
    ),
    encoding='utf-8',
  )
  (queue / 'citrix_workspace_26_04_0.json').write_text(
    json.dumps(
      {
        'attr': 'citrix_workspace_26_04_0',
        'nixpkgs_rev': REV,
        'status': 'already-queued',
        'error': 'citrix-workspace: already queued for triage as citrix_workspace',
        'canonical': 'citrix_workspace',
      }
    ),
    encoding='utf-8',
  )
  assert (
    tool.pending_attrs(  # type: ignore[attr-defined]
      repo, ['citrix_workspace', 'citrix_workspace_26_04_0'], REV
    )
    == []
  )


def test_pending_attrs_skips_blacklisted_current_revision(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  imports = repo / 'imports' / 'nix'
  imports.mkdir(parents=True)
  (imports / 'blacklisted.json').write_text(
    json.dumps(
      {
        'darwin': {
          'attr': 'darwin',
          'nixpkgs_rev': REV,
          'filter': {'metadata.platforms': 'aarch64-darwin'},
        },
        'old-darwin': {
          'attr': 'old-darwin',
          'nixpkgs_rev': OLD_REV,
          'filter': {'metadata.platforms': 'aarch64-darwin'},
        },
      }
    ),
    encoding='utf-8',
  )
  assert tool.pending_attrs(  # type: ignore[attr-defined]
    repo, ['darwin', 'old-darwin', 'new'], REV
  ) == ['old-darwin', 'new']


def test_run_all_prunes_blacklisted_queue_entries(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  repo.mkdir()
  blacklist = repo / 'imports' / 'nix' / 'blacklist.json'
  blacklist.parent.mkdir(parents=True)
  blacklist.write_text(
    json.dumps({'filters': [{'metadata.platforms': 'aarch64-darwin'}]}),
    encoding='utf-8',
  )
  queue = repo / 'imports' / 'queue' / 'nix'
  queue.mkdir(parents=True)
  stale = queue / 'aerospace.json'
  stale.write_text(
    json.dumps(
      {
        'attr': 'aerospace',
        'nixpkgs_rev': REV,
        'status': 'unsupported-platform',
        'error': 'aerospace: not available on host',
        'metadata': {'platforms': ['aarch64-darwin']},
      }
    ),
    encoding='utf-8',
  )
  metadata = _metadata_dir(tmp_path, {'demo': _payload('demo')})
  output = io.StringIO()
  assert (
    tool.run_all(  # type: ignore[attr-defined]
      repo,
      REV,
      ['demo'],
      batch_size=1,
      metadata_dir=metadata,
      out=output,
    )
    == 0
  )
  assert not stale.exists()
  assert (repo / 'imports/nix/blacklisted.json').is_file()
  assert (repo / 'src/sods_packages/imported/nix_demo.py').is_file()


def test_run_all_counts_blacklisted_packages(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  repo.mkdir()
  blacklist = repo / 'imports' / 'nix' / 'blacklist.json'
  blacklist.parent.mkdir(parents=True)
  blacklist.write_text(
    json.dumps({'filters': [{'metadata.platforms': 'aarch64-darwin'}]}),
    encoding='utf-8',
  )
  darwin = _payload('darwin')
  darwin['platforms'] = ['aarch64-darwin']
  metadata = _metadata_dir(tmp_path, {'darwin': darwin})
  output = io.StringIO()
  assert (
    tool.run_all(  # type: ignore[attr-defined]
      repo,
      REV,
      ['darwin'],
      batch_size=1,
      metadata_dir=metadata,
      out=output,
    )
    == 0
  )
  text = output.getvalue()
  assert (
    'nix-import-all: batch 1: 0 imported, 0 queued, 1 blacklisted (0 remaining)' in text
  )
  assert not (repo / 'src/sods_packages/imported/nix_darwin.py').exists()
  assert not (repo / 'imports/queue/nix/darwin.json').exists()
  assert (repo / 'imports/nix/blacklisted.json').is_file()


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


def _scripted_publisher(
  tool: ModuleType, repo_root: Path, responses: list[tuple[str, str, int]]
) -> tuple[Any, list[tuple[str, ...]], list[tuple[str, str, int]]]:
  '''Publishers whose git calls return scripted (stdout, stderr, code) results.'''
  calls: list[tuple[str, ...]] = []
  scripted = list(responses)

  class ScriptedPublisher(tool.GitPublisher):  # type: ignore[misc]
    def _raw_git(self, *arguments: str) -> subprocess.CompletedProcess[str]:
      calls.append(tuple(arguments))
      stdout, stderr, code = scripted.pop(0)
      return subprocess.CompletedProcess(['git', *arguments], code, stdout, stderr)

  return ScriptedPublisher(repo_root), calls, scripted


def test_git_publisher_retries_pull_after_stale_fetch_head(tmp_path: Path) -> None:
  tool = _load_tool()
  multiple = (
    'From github.com:sods-packages\n'
    ' * branch            main       -> FETCH_HEAD\n'
    'fatal: Cannot rebase onto multiple branches.\n'
  )
  publisher, calls, scripted = _scripted_publisher(
    tool,
    tmp_path,
    [('', multiple, 1), ('', '', 0), ('', '', 0), ('', '', 0)],
  )
  publisher.pull_rebase()
  assert not scripted
  assert [call[0] for call in calls] == ['pull', 'diff', 'fetch', 'pull']
  assert calls[2] == ('fetch', 'origin', 'main')


def test_git_publisher_reports_pull_failure_after_stale_fetch_head_retry(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  multiple = 'fatal: Cannot rebase onto multiple branches.\n'
  publisher, calls, scripted = _scripted_publisher(
    tool,
    tmp_path,
    [
      ('', multiple, 1),
      ('', '', 0),
      ('', '', 0),
      ('', multiple, 1),
      ('', '', 0),
      ('', '', 0),
    ],
  )
  with pytest.raises(RuntimeError, match='git pull failed'):
    publisher.pull_rebase()
  assert not scripted
  assert [call[0] for call in calls] == [
    'pull',
    'diff',
    'fetch',
    'pull',
    'diff',
    'diff',
  ]


def test_git_publisher_does_not_retry_other_pull_failures(tmp_path: Path) -> None:
  tool = _load_tool()
  publisher, calls, scripted = _scripted_publisher(
    tool,
    tmp_path,
    [('', 'fatal: unable to access remote\n', 1), ('', '', 0), ('', '', 0)],
  )
  with pytest.raises(RuntimeError, match='git pull failed'):
    publisher.pull_rebase()
  assert not scripted
  assert [call[0] for call in calls] == ['pull', 'diff', 'diff']


def test_git_publisher_rebases_over_concurrent_triage_manifest_updates(
  tmp_path: Path,
) -> None:
  if shutil.which('git') is None:
    pytest.skip('git is required')
  tool = _load_tool()
  for key, value in {
    'GIT_AUTHOR_NAME': 'Import Test',
    'GIT_AUTHOR_EMAIL': 'import@example.invalid',
    'GIT_COMMITTER_NAME': 'Import Test',
    'GIT_COMMITTER_EMAIL': 'import@example.invalid',
  }.items():
    os.environ.setdefault(key, value)
  remote = tmp_path / 'remote.git'
  worker = tmp_path / 'worker'
  triage = tmp_path / 'triage'
  subprocess.run(
    ['git', 'init', '--bare', '--initial-branch=main', str(remote)], check=True
  )
  subprocess.run(['git', 'clone', str(remote), str(worker)], check=True)
  subprocess.run(['git', 'clone', str(remote), str(triage)], check=True)
  for target in (worker, triage):
    subprocess.run(
      ['git', '-C', str(target), 'config', 'user.email', 'test@example.test'],
      check=True,
    )
    subprocess.run(
      ['git', '-C', str(target), 'config', 'user.name', 'Test'], check=True
    )

  def write_index(repo: Path, manifest: dict[str, Any]) -> None:
    manifest_path = repo / 'imports/nix/imported.json'
    registry_path = repo / 'src/sods_packages/__init__.py'
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
      json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    registry_path.write_text(
      tool.nix_import._render_registry(manifest), encoding='utf-8'
    )

  base = {
    'alpha': {'attr': 'alpha', 'module': 'nix_alpha', 'variable': 'nix_alpha'},
    'omega': {'attr': 'omega', 'module': 'nix_omega', 'variable': 'nix_omega'},
  }
  write_index(worker, base)
  subprocess.run(['git', '-C', str(worker), 'add', '-A'], check=True)
  subprocess.run(['git', '-C', str(worker), 'commit', '-m', 'initial'], check=True)
  subprocess.run(['git', '-C', str(worker), 'push', 'origin', 'HEAD:main'], check=True)
  subprocess.run(['git', '-C', str(triage), 'pull', 'origin', 'main'], check=True)

  triage_manifest = dict(base)
  triage_manifest['middle'] = {
    'attr': 'middle',
    'module': 'nix_middle',
    'variable': 'nix_middle',
  }
  write_index(triage, triage_manifest)
  (triage / 'src/sods_packages/imported').mkdir(parents=True, exist_ok=True)
  (triage / 'src/sods_packages/imported/nix_middle.py').write_text(
    'nix_middle = None\n', encoding='utf-8'
  )
  subprocess.run(['git', '-C', str(triage), 'add', '-A'], check=True)
  subprocess.run(
    ['git', '-C', str(triage), 'commit', '-m', 'nix-triage: buildable middle'],
    check=True,
  )
  subprocess.run(['git', '-C', str(triage), 'push', 'origin', 'HEAD:main'], check=True)

  worker_manifest = dict(base)
  worker_manifest['middling'] = {
    'attr': 'middling',
    'module': 'nix_middling',
    'variable': 'nix_middling',
  }
  write_index(worker, worker_manifest)
  (worker / 'src/sods_packages/imported').mkdir(parents=True, exist_ok=True)
  (worker / 'src/sods_packages/imported/nix_middling.py').write_text(
    'nix_middling = None\n', encoding='utf-8'
  )
  publisher = tool.GitPublisher(worker)  # type: ignore[attr-defined]
  assert publisher.publish('nix-import: batch') is True
  subprocess.run(['git', '-C', str(triage), 'pull', 'origin', 'main'], check=True)
  published = json.loads(
    (triage / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert set(published) == {'alpha', 'middle', 'middling', 'omega'}
  registry = (triage / 'src/sods_packages/__init__.py').read_text(encoding='utf-8')
  assert 'nix_middle' in registry and 'nix_middling' in registry


def test_git_publisher_detects_importer_code_changes(tmp_path: Path) -> None:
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
  (repo / 'src/sods').mkdir(parents=True)
  (repo / 'src/sods/core.py').write_text('VALUE = 1\n', encoding='utf-8')
  (repo / 'imports/nix').mkdir(parents=True)
  (repo / 'imports/nix/imported.json').write_text('{}\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', '-A'], check=True)
  subprocess.run(['git', '-C', str(repo), 'commit', '-m', 'initial'], check=True)
  subprocess.run(['git', '-C', str(repo), 'push', '-u', 'origin', 'main'], check=True)
  publisher = tool.GitPublisher(repo)  # type: ignore[attr-defined]
  initial = publisher.revision()
  assert isinstance(initial, str) and len(initial) == 40
  assert publisher.code_changed(initial, initial) is False
  (repo / 'imports/nix/imported.json').write_text('{"demo": {}}\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', '-A'], check=True)
  subprocess.run(['git', '-C', str(repo), 'commit', '-m', 'generated'], check=True)
  generated = publisher.revision()
  assert publisher.code_changed(initial, generated) is False
  (repo / 'src/sods/core.py').write_text('VALUE = 2\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', '-A'], check=True)
  subprocess.run(['git', '-C', str(repo), 'commit', '-m', 'conversion fix'], check=True)
  conversion = publisher.revision()
  assert isinstance(conversion, str)
  assert publisher.code_changed(generated, conversion) is True
  (repo / 'imports/nix/blacklist.json').write_text(
    json.dumps({'filters': [{'metadata.platforms': 'aarch64-darwin'}]}),
    encoding='utf-8',
  )
  subprocess.run(['git', '-C', str(repo), 'add', '-A'], check=True)
  subprocess.run(
    ['git', '-C', str(repo), 'commit', '-m', 'blacklist update'], check=True
  )
  assert publisher.code_changed(conversion, publisher.revision()) is True


def _publisher_repo(tmp_path: Path) -> tuple[Path, Path, ModuleType]:
  '''Create a bare remote plus a publishing clone with generated files.'''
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
  (repo / 'imports/nix').mkdir(parents=True)
  (repo / 'imports/nix/imported.json').write_text('{}\n', encoding='utf-8')
  (repo / 'src/sods_packages/imported').mkdir(parents=True)
  (repo / 'src/sods_packages/imported/nix_demo.py').write_text(
    'DEMO = 1\n', encoding='utf-8'
  )
  return repo, remote, tool


def test_git_publisher_waits_for_transient_index_lock(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  if shutil.which('git') is None:
    pytest.skip('git is required')
  repo, remote, tool = _publisher_repo(tmp_path)
  lock = repo / '.git' / 'index.lock'
  lock.write_text('', encoding='utf-8')
  sleeps: list[float] = []

  def release(seconds: float) -> None:
    sleeps.append(seconds)
    lock.unlink(missing_ok=True)

  monkeypatch.setattr(tool.time, 'sleep', release)
  publisher = tool.GitPublisher(repo)  # type: ignore[attr-defined]
  assert publisher.publish('test batch') is True
  assert sleeps
  assert not lock.exists()
  log = subprocess.run(
    ['git', '--git-dir', str(remote), 'log', '-1', '--format=%s', 'main'],
    capture_output=True,
    text=True,
    check=True,
  )
  assert log.stdout.strip() == 'test batch'


def test_git_publisher_discards_stale_index_lock(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  if shutil.which('git') is None:
    pytest.skip('git is required')
  repo, remote, tool = _publisher_repo(tmp_path)
  lock = repo / '.git' / 'index.lock'
  lock.write_text('', encoding='utf-8')
  stale = time.time() - 3600
  os.utime(lock, (stale, stale))

  def fail_sleep(seconds: float) -> None:
    raise AssertionError('stale lock must not wait for retries')

  monkeypatch.setattr(tool.time, 'sleep', fail_sleep)
  publisher = tool.GitPublisher(repo)  # type: ignore[attr-defined]
  assert publisher.publish('test batch') is True
  assert not lock.exists()
  log = subprocess.run(
    ['git', '--git-dir', str(remote), 'log', '-1', '--format=%s', 'main'],
    capture_output=True,
    text=True,
    check=True,
  )
  assert log.stdout.strip() == 'test batch'


def test_run_all_raises_code_changed_between_batches(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _metadata_dir(
    tmp_path, {'alpha': _payload('alpha'), 'beta': _payload('beta')}
  )

  class Publisher:
    def __init__(self) -> None:
      self.head = '0' * 40
      self.pulls = 0
      self.published: list[str] = []

    def pull_rebase(self) -> None:
      self.pulls += 1
      self.head = str(self.pulls) * 40

    def revision(self) -> str:
      return self.head

    def code_changed(self, base: str, head: str) -> bool:
      return base == '1' * 40 and head == '2' * 40

    def publish(self, message: str) -> bool:
      self.published.append(message)
      return True

  publisher = Publisher()
  output = io.StringIO()
  with pytest.raises(tool.CodeChanged):  # type: ignore[attr-defined]
    tool.run_all(  # type: ignore[attr-defined]
      repo,
      REV,
      ['alpha', 'beta'],
      batch_size=1,
      metadata_dir=metadata,
      publisher=publisher,  # type: ignore[arg-type]
      out=output,
    )
  assert (
    'nix-import-all: batch 1: 1 imported, 0 queued (1 remaining)' in output.getvalue()
  )
  assert len(publisher.published) == 1
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert set(manifest) == {'alpha'}


def test_run_all_restarts_when_code_repository_changes(tmp_path: Path) -> None:
  tool = _load_tool()
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _metadata_dir(
    tmp_path, {'alpha': _payload('alpha'), 'beta': _payload('beta')}
  )

  class CodePublisher:
    def __init__(self) -> None:
      self.head = '1' * 40
      self.pulls = 0

    def pull_fast_forward(self) -> None:
      self.pulls += 1
      self.head = '2' * 40

    def revision(self) -> str:
      return self.head

    def code_changed(self, base: str, head: str) -> bool:
      return base == '1' * 40 and head == '2' * 40

  code_publisher = CodePublisher()
  output = io.StringIO()
  with pytest.raises(tool.CodeChanged):  # type: ignore[attr-defined]
    tool.run_all(  # type: ignore[attr-defined]
      repo,
      REV,
      ['alpha', 'beta'],
      batch_size=1,
      metadata_dir=metadata,
      code_publisher=code_publisher,  # type: ignore[arg-type]
      out=output,
    )
  assert code_publisher.pulls == 1
  assert 'nix-import-all: batch 1' not in output.getvalue()


def test_git_publisher_pull_fast_forward_keeps_local_commits(tmp_path: Path) -> None:
  if shutil.which('git') is None:
    pytest.skip('git is required')
  tool = _load_tool()
  remote = tmp_path / 'remote.git'
  worker = tmp_path / 'worker'
  upstream = tmp_path / 'upstream'
  subprocess.run(
    ['git', 'init', '--bare', '--initial-branch=main', str(remote)], check=True
  )
  subprocess.run(['git', 'clone', str(remote), str(worker)], check=True)
  subprocess.run(
    ['git', '-C', str(worker), 'config', 'user.email', 'test@example.test'],
    check=True,
  )
  subprocess.run(['git', '-C', str(worker), 'config', 'user.name', 'Test'], check=True)
  (worker / 'src/sods').mkdir(parents=True)
  (worker / 'src/sods/core.py').write_text('VALUE = 1\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(worker), 'add', '-A'], check=True)
  subprocess.run(['git', '-C', str(worker), 'commit', '-m', 'initial'], check=True)
  subprocess.run(['git', '-C', str(worker), 'push', '-u', 'origin', 'main'], check=True)
  subprocess.run(['git', 'clone', str(remote), str(upstream)], check=True)
  subprocess.run(
    ['git', '-C', str(upstream), 'config', 'user.email', 'test@example.test'],
    check=True,
  )
  subprocess.run(
    ['git', '-C', str(upstream), 'config', 'user.name', 'Test'], check=True
  )
  (upstream / 'src/sods/core.py').write_text('VALUE = 2\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(upstream), 'add', '-A'], check=True)
  subprocess.run(
    ['git', '-C', str(upstream), 'commit', '-m', 'conversion fix'], check=True
  )
  subprocess.run(['git', '-C', str(upstream), 'push', 'origin', 'main'], check=True)
  publisher = tool.GitPublisher(worker)  # type: ignore[attr-defined]
  publisher.pull_fast_forward()
  assert (worker / 'src/sods/core.py').read_text(encoding='utf-8') == 'VALUE = 2\n'

  (worker / 'src/sods/local.py').write_text('LOCAL = 1\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(worker), 'add', '-A'], check=True)
  subprocess.run(['git', '-C', str(worker), 'commit', '-m', 'local'], check=True)
  local = publisher.revision()
  (upstream / 'src/sods/other.py').write_text('OTHER = 1\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(upstream), 'add', '-A'], check=True)
  subprocess.run(
    ['git', '-C', str(upstream), 'commit', '-m', 'upstream change'], check=True
  )
  subprocess.run(['git', '-C', str(upstream), 'push', 'origin', 'main'], check=True)
  with pytest.raises(RuntimeError):
    publisher.pull_fast_forward()
  assert publisher.revision() == local
  assert (worker / 'src/sods/local.py').is_file()
