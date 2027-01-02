'''Tests for tools/nix_import.py.'''

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parents[1]
REV = 'a' * 40
SHA = 'b' * 64


def _load_tool() -> ModuleType:
  path = ROOT / 'tools' / 'nix_import.py'
  spec = importlib.util.spec_from_file_location('nix_import_tool', path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules['nix_import_tool'] = module
  spec.loader.exec_module(module)
  return module


def _payload(name: str = 'demo', build_system: str = 'gnu') -> dict[str, object]:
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


def _setup(
  tmp_path: Path, targets: list[str], metadata: dict[str, object]
) -> tuple[object, Path, Path]:
  tool = _load_tool()
  targets_path = tmp_path / 'targets.txt'
  targets_path.write_text('\n'.join(targets) + '\n', encoding='utf-8')
  metadata_dir = tmp_path / 'metadata'
  metadata_dir.mkdir()
  for slug, value in metadata.items():
    if isinstance(value, str):
      (metadata_dir / f'{slug}.err').write_text(value, encoding='utf-8')
    else:
      (metadata_dir / f'{slug}.json').write_text(json.dumps(value), encoding='utf-8')
  return tool, targets_path, metadata_dir


def _run(
  tool: object,
  tmp_path: Path,
  targets_path: Path,
  metadata_dir: Path,
  repo_root: Path | None = None,
) -> int:
  return tool.main(  # type: ignore[attr-defined]
    [
      '--repo-root',
      str(repo_root or tmp_path / 'repo'),
      '--targets',
      str(targets_path),
      '--nixpkgs-rev',
      REV,
      '--metadata-dir',
      str(metadata_dir),
    ]
  )


def test_run_import_writes_module_manifest_registry_and_clears_queue(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(tmp_path, ['demo'], {'demo': _payload()})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'imported demo -> src/sods_packages/imported/nix_demo.py' in output
  assert 'summary: 1 imported, 0 queued' in output
  module = repo / 'src/sods_packages/imported/nix_demo.py'
  assert module.is_file()
  assert 'nix_demo = package(' in module.read_text(encoding='utf-8')
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert manifest == {
    'demo': {
      'attr': 'demo',
      'module': 'nix_demo',
      'variable': 'nix_demo',
      'nixpkgs_rev': REV,
    }
  }
  registry = (repo / 'src/sods_packages/__init__.py').read_text(encoding='utf-8')
  assert 'from sods_packages.imported.nix_demo import nix_demo' in registry
  assert 'PACKAGES: Map[str, Package] = Map([' in registry
  assert "('demo', nix_demo)" in registry
  assert not (repo / 'imports/queue/nix/demo.json').exists()


def test_conversion_failure_is_queued_with_metadata(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  bad = _payload('bad', build_system='waf')
  tool, targets, metadata = _setup(tmp_path, ['bad'], {'bad': bad})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued bad -> imports/queue/nix/bad.json: bad: unsupported build system: waf'
    in output
  )
  queue_file = repo / 'imports/queue/nix/bad.json'
  queue = json.loads(queue_file.read_text(encoding='utf-8'))
  assert queue['attr'] == 'bad'
  assert queue['nixpkgs_rev'] == REV
  assert queue['status'] == 'needs-triage'
  assert queue['error'] == 'bad: unsupported build system: waf'
  assert queue['metadata'] == bad
  assert not (repo / 'src/sods_packages/imported/nix_bad.py').exists()


def test_requeue_preserves_triage_bookkeeping(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''Re-queueing a triaged attr must not reset the harness's attempt record.

  The triage harness re-runs the importer for a queued attr before starting a
  session.  When the retry still fails it rewrites the queue entry with the
  current error, but ``attempts`` and the previous session's findings belong to
  the harness and must survive so the session rotates fairly and can continue
  from the earlier attempt.
  '''
  repo = tmp_path / 'repo'
  queue_dir = repo / 'imports/queue/nix'
  queue_dir.mkdir(parents=True)
  existing = {
    'attempts': 2,
    'attr': 'bad',
    'error': 'bad: stale error',
    'last_triage_at': '2026-12-27T10:00:00Z',
    'last_triage_error': 'session budget exhausted mid-build',
    'metadata': None,
    'nixpkgs_rev': REV,
    'status': 'needs-triage',
  }
  queue_file = queue_dir / 'bad.json'
  queue_file.write_text(json.dumps(existing), encoding='utf-8')
  bad = _payload('bad', build_system='waf')
  tool, targets, metadata = _setup(tmp_path, ['bad'], {'bad': bad})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  capsys.readouterr()
  queue = json.loads(queue_file.read_text(encoding='utf-8'))
  assert queue['attempts'] == 2
  assert queue['last_triage_at'] == '2026-12-27T10:00:00Z'
  assert queue['last_triage_error'] == 'session budget exhausted mid-build'
  assert queue['error'] == 'bad: unsupported build system: waf'
  assert queue['metadata'] == bad


def test_terminal_requeue_drops_triage_bookkeeping(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A terminal reclassification retires the entry, so no attempt state is kept.'''
  repo = tmp_path / 'repo'
  queue_dir = repo / 'imports/queue/nix'
  queue_dir.mkdir(parents=True)
  queue_file = queue_dir / 'hook.json'
  queue_file.write_text(
    json.dumps(
      {
        'attempts': 2,
        'attr': 'hook',
        'error': 'hook: stale error',
        'last_triage_at': '2026-12-27T10:00:00Z',
        'last_triage_error': 'session budget exhausted mid-build',
        'metadata': None,
        'nixpkgs_rev': REV,
        'status': 'needs-triage',
      }
    ),
    encoding='utf-8',
  )
  hook = _payload('hook')
  hook['source'] = None
  hook['packageKind'] = 'hook'
  tool, targets, metadata = _setup(tmp_path, ['hook'], {'hook': hook})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  capsys.readouterr()
  queue = json.loads(queue_file.read_text(encoding='utf-8'))
  assert queue['status'] == 'not-a-package'
  assert 'attempts' not in queue
  assert 'last_triage_at' not in queue
  assert 'last_triage_error' not in queue


def test_variant_attributes_of_a_queued_package_are_not_queued_again(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  stable = _payload('demo', build_system='waf')
  stable['attr'] = 'demo'
  versioned = _payload('demo', build_system='waf')
  versioned['attr'] = 'demo_2'
  versioned['name'] = 'demo-2.0'
  versioned['version'] = '2.0'
  tool, targets, metadata = _setup(
    tmp_path,
    ['demo', 'demo_2'],
    {'demo': stable, 'demo_2': versioned},
  )
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued demo -> imports/queue/nix/demo.json: demo: unsupported build system: waf'
    in output
  )
  assert (
    'queued demo_2 -> imports/queue/nix/demo_2.json: demo: already queued for '
    'triage as demo' in output
  )
  primary = json.loads(
    (repo / 'imports/queue/nix/demo.json').read_text(encoding='utf-8')
  )
  assert primary['status'] == 'needs-triage'
  assert primary['metadata'] == stable
  duplicate = json.loads(
    (repo / 'imports/queue/nix/demo_2.json').read_text(encoding='utf-8')
  )
  assert duplicate['status'] == 'already-queued'
  assert duplicate['canonical'] == 'demo'
  assert duplicate['metadata'] is None
  assert 'already queued for triage as demo' in duplicate['error']


def test_variant_attribute_dedupes_against_an_existing_queue_entry(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  queue_dir = repo / 'imports/queue/nix'
  queue_dir.mkdir(parents=True)
  existing = _payload('demo', build_system='waf')
  existing['attr'] = 'demo'
  (queue_dir / 'demo.json').write_text(
    json.dumps(
      {
        'attr': 'demo',
        'nixpkgs_rev': REV,
        'status': 'needs-triage',
        'error': 'demo: unsupported build system: waf',
        'metadata': existing,
      }
    ),
    encoding='utf-8',
  )
  alias = _payload('demo', build_system='waf')
  alias['attr'] = 'demo-beta'
  tool, targets, metadata = _setup(tmp_path, ['demo-beta'], {'demo_beta': alias})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  queue = json.loads((queue_dir / 'demo_beta.json').read_text(encoding='utf-8'))
  assert queue['status'] == 'already-queued'
  assert queue['canonical'] == 'demo'
  assert queue['metadata'] is None


def test_queue_entry_from_another_revision_does_not_dedupe(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  queue_dir = repo / 'imports/queue/nix'
  queue_dir.mkdir(parents=True)
  stale = _payload('demo', build_system='waf')
  (queue_dir / 'demo.json').write_text(
    json.dumps(
      {
        'attr': 'demo',
        'nixpkgs_rev': 'c' * 40,
        'status': 'needs-triage',
        'error': 'demo: unsupported build system: waf',
        'metadata': stale,
      }
    ),
    encoding='utf-8',
  )
  versioned = _payload('demo', build_system='waf')
  versioned['attr'] = 'demo_2'
  versioned['name'] = 'demo-2.0'
  versioned['version'] = '2.0'
  tool, targets, metadata = _setup(tmp_path, ['demo_2'], {'demo_2': versioned})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  queue = json.loads((queue_dir / 'demo_2.json').read_text(encoding='utf-8'))
  assert queue['status'] == 'needs-triage'
  assert queue['metadata'] == versioned


def test_unknown_attribute_is_recorded_as_terminal(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(
    tmp_path, ['broken'], {'broken': 'nix package not found: broken'}
  )
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'queued broken -> imports/queue/nix/broken.json' in output
  queue = json.loads(
    (repo / 'imports/queue/nix/broken.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'unknown-attribute'
  assert queue['error'] == 'broken: attribute not found in pinned Nixpkgs'
  assert queue['metadata'] is None


def test_evaluation_failure_is_queued(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(
    tmp_path, ['broken'], {'broken': 'nix eval failed for broken: unpack failed'}
  )
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'queued broken -> imports/queue/nix/broken.json' in output
  queue = json.loads(
    (repo / 'imports/queue/nix/broken.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'needs-triage'
  assert queue['error'] == 'nix eval failed for broken: unpack failed'
  assert queue['metadata'] is None


def test_blacklisted_package_is_not_imported_and_removed_from_queue(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  blacklist = repo / 'imports/nix/blacklist.json'
  blacklist.parent.mkdir(parents=True)
  blacklist.write_text(
    json.dumps({'filters': [{'metadata.platforms': 'aarch64-darwin'}]}),
    encoding='utf-8',
  )
  darwin = _payload('darwin')
  darwin['availableOnHost'] = False
  darwin['platforms'] = ['aarch64-darwin']
  queue_dir = repo / 'imports/queue/nix'
  queue_dir.mkdir(parents=True)
  (queue_dir / 'darwin.json').write_text(
    json.dumps(
      {
        'attr': 'darwin',
        'nixpkgs_rev': REV,
        'status': 'unsupported-platform',
        'error': 'darwin: not available on host',
        'metadata': darwin,
      }
    ),
    encoding='utf-8',
  )
  tool, targets, metadata = _setup(tmp_path, ['darwin'], {'darwin': darwin})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'blacklisted darwin' in output
  assert 'summary: 0 imported, 0 queued, 1 blacklisted' in output
  assert not (repo / 'src/sods_packages/imported/nix_darwin.py').exists()
  assert not (queue_dir / 'darwin.json').exists()
  blacklisted = json.loads(
    (repo / 'imports/nix/blacklisted.json').read_text(encoding='utf-8')
  )
  assert blacklisted == {
    'darwin': {
      'attr': 'darwin',
      'filter': {'metadata.platforms': 'aarch64-darwin'},
      'nixpkgs_rev': REV,
    }
  }


def test_blacklist_prunes_matching_queue_entries_for_untargeted_attrs(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  blacklist = repo / 'imports/nix/blacklist.json'
  blacklist.parent.mkdir(parents=True)
  blacklist.write_text(
    json.dumps({'filters': [{'metadata.platforms': 'aarch64-darwin'}]}),
    encoding='utf-8',
  )
  queue_dir = repo / 'imports/queue/nix'
  queue_dir.mkdir(parents=True)
  stale = queue_dir / 'stale.json'
  stale.write_text(
    json.dumps(
      {
        'attr': 'stale',
        'nixpkgs_rev': REV,
        'status': 'needs-triage',
        'error': 'stale: unsupported build system',
        'metadata': {'platforms': ['aarch64-darwin']},
      }
    ),
    encoding='utf-8',
  )
  tool, targets, metadata = _setup(tmp_path, ['demo'], {'demo': _payload()})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  assert not stale.exists()
  assert 'imported demo' in capsys.readouterr().out
  blacklisted = json.loads(
    (repo / 'imports/nix/blacklisted.json').read_text(encoding='utf-8')
  )
  assert set(blacklisted) == {'stale'}


def test_unavailable_platform_package_is_queued_outside_triage(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  darwin = _payload('darwin')
  darwin['availableOnHost'] = False
  darwin['platforms'] = ['aarch64-darwin']
  tool, targets, metadata = _setup(tmp_path, ['darwin'], {'darwin': darwin})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued darwin -> imports/queue/nix/darwin.json: darwin: not available on the '
    'import host platform (Nixpkgs platforms: aarch64-darwin)' in output
  )
  queue = json.loads(
    (repo / 'imports/queue/nix/darwin.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'unsupported-platform'
  assert queue['metadata'] == darwin
  assert not (repo / 'src/sods_packages/imported/nix_darwin.py').exists()


def test_nix_build_hook_is_queued_outside_triage(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  hook = _payload('hook')
  hook['source'] = None
  hook['packageKind'] = 'hook'
  tool, targets, metadata = _setup(tmp_path, ['hook'], {'hook': hook})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'queued hook -> imports/queue/nix/hook.json: hook: Nix build hook' in output
  queue = json.loads((repo / 'imports/queue/nix/hook.json').read_text(encoding='utf-8'))
  assert queue['status'] == 'not-a-package'
  assert not (repo / 'src/sods_packages/imported/nix_hook.py').exists()


def test_nix_stdenv_is_queued_outside_triage(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  stdenv = _payload('stdenv-linux')
  stdenv['version'] = '26.05pre-git'
  stdenv['name'] = 'stdenv-linux'
  stdenv['buildSystem'] = 'unknown'
  stdenv['source'] = None
  stdenv['packageKind'] = 'stdenv'
  tool, targets, metadata = _setup(tmp_path, ['stdenv-linux'], {'stdenv_linux': stdenv})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued stdenv-linux -> imports/queue/nix/stdenv_linux.json: stdenv-linux: '
    'Nix stdenv build environment' in output
  )
  queue = json.loads(
    (repo / 'imports/queue/nix/stdenv_linux.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'not-a-package'
  assert not (repo / 'src/sods_packages/imported/nix_stdenv_linux.py').exists()


def test_unavailable_source_is_queued_outside_triage(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  local = _payload('local')
  local['source'] = None
  local['sourceReason'] = 'local'
  tool, targets, metadata = _setup(tmp_path, ['local'], {'local': local})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued local -> imports/queue/nix/local.json: local: source is a local path'
    in output
  )
  queue = json.loads(
    (repo / 'imports/queue/nix/local.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'source-unavailable'
  assert not (repo / 'src/sods_packages/imported/nix_local.py').exists()


def test_core_name_collision_is_queued_outside_triage(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(tmp_path, ['hello'], {'hello': _payload('hello')})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued hello -> imports/queue/nix/hello.json: hello: already provided by the '
    'built-in SODS package set' in output
  )
  queue = json.loads(
    (repo / 'imports/queue/nix/hello.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'already-provided'
  assert not (repo / 'src/sods_packages/imported/nix_hello.py').exists()


def test_attribute_name_collision_with_core_package_is_already_provided(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  # An attr whose name matches a core SODS package (``bc``) must not be queued
  # for triage even when its pname differs from the attribute name.
  stable = _payload('demo')
  stable['attr'] = 'demo-stable'
  colliding = _payload('demo')
  colliding['attr'] = 'bc'
  tool, targets, metadata = _setup(
    tmp_path,
    ['demo-stable', 'bc'],
    {'demo_stable': stable, 'bc': colliding},
  )
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'queued bc -> imports/queue/nix/bc.json' in output
  queue = json.loads((repo / 'imports/queue/nix/bc.json').read_text(encoding='utf-8'))
  assert queue['status'] == 'already-provided'
  assert 'already provided by the built-in SODS package set' in queue['error']


def test_same_pname_is_imported_under_the_attribute_name(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  stable = _payload('demo')
  stable['attr'] = 'demo-stable'
  beta = _payload('demo')
  beta['attr'] = 'demo-beta'
  tool, targets, metadata = _setup(
    tmp_path,
    ['demo-stable', 'demo-beta'],
    {'demo_stable': stable, 'demo_beta': beta},
  )
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'imported demo-stable -> src/sods_packages/imported/nix_demo.py' in output
  assert 'imported demo-beta -> src/sods_packages/imported/nix_demo_beta.py' in output
  assert 'summary: 2 imported, 0 queued' in output
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert manifest['demo']['attr'] == 'demo-stable'
  assert manifest['demo-beta']['attr'] == 'demo-beta'
  assert not (repo / 'imports/queue/nix/demo_beta.json').exists()


def test_canonical_attribute_replaces_versioned_import(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'demo': {
          'attr': 'demo_202103',
          'module': 'nix_demo',
          'variable': 'nix_demo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  module_path = repo / 'src' / 'sods_packages' / 'imported' / 'nix_demo.py'
  module_path.parent.mkdir(parents=True)
  module_path.write_text('# old version\n', encoding='utf-8')
  queue_path = repo / 'imports' / 'queue' / 'nix' / 'demo.json'
  queue_path.parent.mkdir(parents=True)
  queue_path.write_text('{}\n', encoding='utf-8')
  tool, targets, metadata = _setup(tmp_path, ['demo'], {'demo': _payload('demo')})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'imported demo -> src/sods_packages/imported/nix_demo.py' in output
  assert 'summary: 1 imported, 0 queued' in output
  assert not queue_path.exists()
  assert "version='1.0'" in module_path.read_text(encoding='utf-8')
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['demo']['attr'] == 'demo'
  assert manifest['demo']['module'] == 'nix_demo'


def test_success_removes_a_stale_queue_entry(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  queue = repo / 'imports/queue/nix/demo.json'
  queue.parent.mkdir(parents=True)
  queue.write_text('{}\n', encoding='utf-8')
  tool, targets, metadata = _setup(tmp_path, ['demo'], {'demo': _payload()})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  assert not queue.exists()
  assert (repo / 'src/sods_packages/imported/nix_demo.py').is_file()


def test_invalid_target_returns_error_status(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(tmp_path, ['bad target'], {})
  assert _run(tool, tmp_path, targets, metadata, repo) == 2
  assert 'invalid target' in capsys.readouterr().err


def test_main_passes_nix_bin_to_evaluator(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  targets = tmp_path / 'targets.txt'
  targets.write_text('demo\n', encoding='utf-8')
  tool = _load_tool()
  captured: dict[str, object] = {}

  def fake_eval(
    attr: str, revision: str, *, repo_root: Path, nix_bin: str = 'nix'
  ) -> dict[str, object]:
    captured['attr'] = attr
    captured['nix_bin'] = nix_bin
    return _payload('demo')

  monkeypatch.setattr(tool, 'evaluate_nix_package', fake_eval)
  assert (
    tool.main(  # type: ignore[attr-defined]
      [
        '--repo-root',
        str(repo),
        '--targets',
        str(targets),
        '--nixpkgs-rev',
        REV,
        '--nix-bin',
        '/opt/nix-docker',
      ]
    )
    == 0
  )
  assert captured == {'attr': 'demo', 'nix_bin': '/opt/nix-docker'}


def test_output_repo_is_separate_from_code_repo(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  tool = _load_tool()
  code_repo = tmp_path / 'code'
  output_repo = tmp_path / 'output'
  code_repo.mkdir()
  output_repo.mkdir()
  targets = tmp_path / 'targets.txt'
  targets.write_text('demo\n', encoding='utf-8')
  metadata = tmp_path / 'metadata'
  metadata.mkdir()
  (metadata / 'demo.json').write_text(json.dumps(_payload()), encoding='utf-8')
  assert (
    tool.main(  # type: ignore[attr-defined]
      [
        '--repo-root',
        str(code_repo),
        '--output-repo',
        str(output_repo),
        '--targets',
        str(targets),
        '--nixpkgs-rev',
        REV,
        '--metadata-dir',
        str(metadata),
      ]
    )
    == 0
  )
  assert (
    'imported demo -> src/sods_packages/imported/nix_demo.py' in capsys.readouterr().out
  )
  assert (output_repo / 'src/sods_packages/imported/nix_demo.py').is_file()
  assert (output_repo / 'imports/nix/imported.json').is_file()
  assert not (code_repo / 'src/sods_packages').exists()
  assert not (code_repo / 'imports/nix/imported.json').exists()


def _graph_metadata() -> dict[str, object]:
  root = _payload('demo')
  dependency = _payload('depdemo')
  root_node = dict(root)
  root_node['drvPath'] = 'root.drv'
  root_node['dependencies'] = ['depdemo.drv']
  dependency_node = dict(dependency)
  dependency_node['drvPath'] = 'depdemo.drv'
  dependency_node['dependencies'] = []
  root['drvPath'] = 'root.drv'
  root['dependencyGraph'] = {
    'root.drv': root_node,
    'depdemo.drv': dependency_node,
  }
  return root


def test_dependency_graph_is_imported_before_root(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(tmp_path, ['demo'], {'demo': _graph_metadata()})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'summary: 1 imported, 0 queued' in output
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  dependency_module = (repo / 'src/sods_packages/imported/nix_depdemo.py').read_text(
    encoding='utf-8'
  )
  assert 'from sods_packages.imported.nix_depdemo import nix_depdemo' in root_module
  assert '  inputs=(\n    nix_depdemo,\n  ),' in root_module
  assert 'inputs=' not in dependency_module
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert manifest['demo']['attr'] == 'demo'
  assert manifest['depdemo']['attr'] == 'dependency:depdemo.drv'
  registry = (repo / 'src/sods_packages/__init__.py').read_text(encoding='utf-8')
  assert "('demo', nix_demo)" in registry
  assert "('depdemo', nix_depdemo)" in registry


def _write_existing_module(repo: Path, name: str, text: str) -> Path:
  path = repo / 'src/sods_packages/imported' / f'nix_{name}.py'
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text, encoding='utf-8')
  return path


def _existing_gnu_module(name: str, *, header: bool = True, phases: str = '') -> str:
  lines = []
  if header:
    lines.append('# Generated by tools/nix_import.py; do not edit.')
  lines += [
    'from __future__ import annotations',
    '',
    'from sods.pkgs.buildsystems import gnu_build_system',
    'from sods.pkgs.origin import origin',
    'from sods.pkgs.package import package',
    '',
    f'nix_{name} = package(',
    f"  name='{name}',",
    "  version='1.0',",
    '  source=origin(',
    f"    name='{name}-1.0.tar.gz',",
    f'    sha256={SHA!r},',
    f"    url='https://example.test/{name}-1.0.tar.gz',",
    '  ),',
    '  build_system=gnu_build_system,',
  ]
  if phases:
    lines.append(phases)
  lines += [
    '  impure_host_toolchain=True,',
    "  synopsis='Demo package',",
    "  home_page='https://example.test/demo',",
    "  license='MIT',",
    ')',
    '',
  ]
  return '\n'.join(lines)


def _manifest_with_dependencies(names: list[str]) -> dict[str, object]:
  return {
    name: {
      'attr': f'dependency:{name}.drv',
      'module': f'nix_{name}',
      'variable': f'nix_{name}',
      'nixpkgs_rev': REV,
    }
    for name in names
  }


def test_stale_dependency_module_gains_static_build_flags(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['configureFlags'] = [
    '--enable-demo',
    '--with-datadir=$(out)/share',
    '--with-devlib=/02qcpld1y6xhs5gz9bchpxaw0xdhmsp5dv88lh25r2ss44kh8dxz/lib',
    '--with-expat=/nix/store/00000000000000000000000000000000-expat',
  ]
  root = graph['root.drv']
  assert isinstance(root, dict)
  metadata['buildSystem'] = 'unknown'
  root['buildSystem'] = 'unknown'
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 0 imported, 1 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert 'from sods.core.text import Text' in text
  assert "  configure_flags=(\n    Text('--enable-demo')," in text
  assert "    Text('--with-datadir=@OUT@/share')," in text
  assert '/nix/store/' not in text
  assert '/02qcpld1y6xhs5gz9bchpxaw0xdhmsp5dv88lh25r2ss44kh8dxz' not in text
  compile(text, f'nix_depdemo.py', 'exec')
  # A second pass over the refreshed graph is a no-op.
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert tool._refresh_build_system_flags(repo, metadata, manifest) == []  # type: ignore[attr-defined]
  assert module.read_text(encoding='utf-8') == text


def test_stale_dependency_module_gains_make_and_install_flags(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''glibc keeps /etc out of the sandbox through installFlags sysconfdir.'''
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['makeFlags'] = ['zonedir=/usr/share/zoneinfo']
  dependency_node['installFlags'] = ['sysconfdir=$(out)/etc']
  root = graph['root.drv']
  assert isinstance(root, dict)
  metadata['buildSystem'] = 'unknown'
  root['buildSystem'] = 'unknown'
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 0 imported, 1 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert "  make_flags=(\n    Text('zonedir=/usr/share/zoneinfo'),\n  )," in text
  assert "  install_flags=(\n    Text('sysconfdir=@OUT@/etc'),\n  )," in text
  compile(text, 'nix_depdemo.py', 'exec')
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert tool._refresh_build_system_flags(repo, metadata, manifest) == []  # type: ignore[attr-defined]
  assert module.read_text(encoding='utf-8') == text


def test_partially_backfilled_module_gains_missing_flag_lists(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A module refreshed before makeFlags/installFlags support gains them.'''
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['configureFlags'] = ['--enable-demo']
  dependency_node['installFlags'] = ['sysconfdir=$(out)/etc']
  root = graph['root.drv']
  assert isinstance(root, dict)
  metadata['buildSystem'] = 'unknown'
  root['buildSystem'] = 'unknown'
  existing = _existing_gnu_module('depdemo').replace(
    'from sods.pkgs.buildsystems import gnu_build_system\n',
    'from sods.core.text import Text\n'
    'from sods.pkgs.buildsystems import gnu_build_system\n',
  )
  existing = existing.replace(
    '  build_system=gnu_build_system,\n',
    '  build_system=gnu_build_system,\n'
    "  configure_flags=(\n    Text('--enable-demo'),\n  ),\n",
  )
  module = _write_existing_module(repo, 'depdemo', existing)
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 0 imported, 1 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert text.count('configure_flags=') == 1
  assert "  install_flags=(\n    Text('sysconfdir=@OUT@/etc'),\n  )," in text
  compile(text, 'nix_depdemo.py', 'exec')


def test_static_build_flag_refresh_leaves_hand_edited_modules_alone(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  root = graph['root.drv']
  assert isinstance(root, dict)
  dependency_keys = ['depdemo.drv']
  for name in ('depcustom', 'dephand'):
    node = dict(_payload(name))
    node['drvPath'] = f'{name}.drv'
    node['dependencies'] = []
    node['configureFlags'] = ['--enable-demo']
    graph[f'{name}.drv'] = node
    dependency_keys.append(f'{name}.drv')
  root['dependencies'] = dependency_keys
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['configureFlags'] = ['--enable-demo']
  stale = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  custom = _write_existing_module(
    repo,
    'depcustom',
    _existing_gnu_module('depcustom').replace(
      '  build_system=gnu_build_system,\n',
      '  build_system=gnu_build_system,\n'
      "  configure_flags=(\n    Text('--enable-custom'),\n  ),\n",
    ),
  )
  hand = _write_existing_module(
    repo, 'dephand', _existing_gnu_module('dephand', header=False)
  )
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(
      _manifest_with_dependencies(['depdemo', 'depcustom', 'dephand']),
      indent=2,
    )
    + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  assert "    Text('--enable-demo')," in stale.read_text(encoding='utf-8')
  assert "Text('--enable-demo')" not in custom.read_text(encoding='utf-8')
  assert "Text('--enable-custom')" in custom.read_text(encoding='utf-8')
  assert hand.read_text(encoding='utf-8') == _existing_gnu_module(
    'dephand', header=False
  )


def test_stale_dependency_module_gains_check_skip(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['doCheck'] = False
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert (
    '  build_system=gnu_build_system,\n'
    "  phases=gnu_build_system.phases.skip('check'),\n"
  ) in text
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['depdemo']['attr'] == 'dependency:depdemo.drv'
  assert manifest['demo']['attr'] == 'demo'


def test_compact_custom_dependency_inputs_are_not_duplicated(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A hand-edited compact ``inputs=(...)`` tuple must not gain a second block.

  The importer appends missing graph inputs as a canonical ``inputs=(...)``
  block.  Appending one to a module that already carries a compact tuple
  duplicates the keyword argument and leaves the whole package registry
  unimportable.
  '''
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  helper = dict(_payload('dephelper'))
  helper['drvPath'] = 'dephelper.drv'
  helper['dependencies'] = []
  graph['dephelper.drv'] = helper
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['dependencies'] = ['dephelper.drv']
  custom_text = _existing_gnu_module('depdemo').replace(
    '  impure_host_toolchain=True,\n',
    '  inputs=(nix_dephelper,),\n  impure_host_toolchain=True,\n',
  )
  custom_text = custom_text.replace(
    'from sods.pkgs.package import package\n',
    'from sods.pkgs.package import package\n'
    'from sods_packages.imported.nix_dephelper import nix_dephelper\n',
  )
  module = _write_existing_module(repo, 'depdemo', custom_text)
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo', 'dephelper']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  assert module.read_text(encoding='utf-8') == custom_text


def test_stale_dependency_check_skip_leaves_custom_modules_alone(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  root = graph['root.drv']
  assert isinstance(root, dict)
  dependency_keys = ['depdemo.drv']
  for name, do_check in (
    ('depcustom', False),
    ('dephand', False),
    ('depcheck', True),
  ):
    node = dict(_payload(name))
    node['drvPath'] = f'{name}.drv'
    node['dependencies'] = []
    node['doCheck'] = do_check
    graph[f'{name}.drv'] = node
    dependency_keys.append(f'{name}.drv')
  root['dependencies'] = dependency_keys
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['doCheck'] = False
  stale = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  custom = _write_existing_module(
    repo,
    'depcustom',
    _existing_gnu_module(
      'depcustom', phases="  phases=gnu_build_system.phases.skip('install'),"
    ),
  )
  hand = _write_existing_module(
    repo, 'dephand', _existing_gnu_module('dephand', header=False)
  )
  checked = _write_existing_module(repo, 'depcheck', _existing_gnu_module('depcheck'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(
      _manifest_with_dependencies(['depdemo', 'depcustom', 'dephand', 'depcheck']),
      indent=2,
    )
    + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  assert "  phases=gnu_build_system.phases.skip('check')," in stale.read_text(
    encoding='utf-8'
  )
  assert custom.read_text(encoding='utf-8') == _existing_gnu_module(
    'depcustom', phases="  phases=gnu_build_system.phases.skip('install'),"
  )
  assert hand.read_text(encoding='utf-8') == _existing_gnu_module(
    'dephand', header=False
  )
  assert checked.read_text(encoding='utf-8') == _existing_gnu_module('depcheck')


def test_queued_target_still_refreshes_dependency_check_skip(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['doCheck'] = False
  root = graph['root.drv']
  assert isinstance(root, dict)
  metadata['buildSystem'] = 'unknown'
  root['buildSystem'] = 'unknown'
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 0 imported, 1 queued' in capsys.readouterr().out
  assert "  phases=gnu_build_system.phases.skip('check')," in module.read_text(
    encoding='utf-8'
  )
  assert (repo / 'imports/queue/nix/demo.json').is_file()


def test_stale_dependency_module_switches_build_system(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['buildSystem'] = 'openssl'
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert 'from sods.pkgs.buildsystems import openssl_build_system' in text
  assert '  build_system=openssl_build_system,' in text
  assert 'gnu_build_system' not in text
  # A second pass over the refreshed graph is a no-op.
  refreshed = tool._refresh_build_systems(repo, metadata)  # type: ignore[attr-defined]
  assert refreshed == []
  assert module.read_text(encoding='utf-8') == text


def test_stale_build_system_refresh_leaves_custom_modules_alone(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  root = graph['root.drv']
  assert isinstance(root, dict)
  dependency_keys = ['depdemo.drv']
  for name in ('depcustom', 'dephand'):
    node = dict(_payload(name))
    node['drvPath'] = f'{name}.drv'
    node['dependencies'] = []
    node['buildSystem'] = 'openssl'
    graph[f'{name}.drv'] = node
    dependency_keys.append(f'{name}.drv')
  root['dependencies'] = dependency_keys
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['buildSystem'] = 'openssl'
  stale = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  custom = _write_existing_module(
    repo,
    'depcustom',
    _existing_gnu_module(
      'depcustom', phases="  phases=gnu_build_system.phases.skip('install'),"
    ),
  )
  hand = _write_existing_module(
    repo, 'dephand', _existing_gnu_module('dephand', header=False)
  )
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(
      _manifest_with_dependencies(['depdemo', 'depcustom', 'dephand']),
      indent=2,
    )
    + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  assert '  build_system=openssl_build_system,' in stale.read_text(encoding='utf-8')
  assert custom.read_text(encoding='utf-8') == _existing_gnu_module(
    'depcustom', phases="  phases=gnu_build_system.phases.skip('install'),"
  )
  assert hand.read_text(encoding='utf-8') == _existing_gnu_module(
    'dephand', header=False
  )


def test_dependency_without_fetchable_source_uses_host_toolchain(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  hook = dict(_payload('nuke-refs'))
  hook['pname'] = ''
  hook['name'] = 'nuke-refs'
  hook['version'] = ''
  hook['source'] = {
    'name': '',
    'url': None,
    'urls': [],
    'sha256': '',
    'outputHashMode': 'flat',
    'rev': '',
  }
  hook['drvPath'] = 'nuke-refs.drv'
  hook['dependencies'] = []
  graph['nuke-refs.drv'] = hook
  root = graph['root.drv']
  assert isinstance(root, dict)
  root['dependencies'] = ['depdemo.drv', 'nuke-refs.drv']
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  dependency['dependencies'] = ['nuke-refs.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert '  inputs=(\n    nix_depdemo,\n  ),' in root_module
  assert 'nuke_refs' not in root_module
  assert not (repo / 'src/sods_packages/imported/nix_nuke_refs.py').exists()
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert 'nuke-refs' not in manifest


def test_host_toolchain_dependency_is_skipped(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  cmake = dict(_payload('cmake'))
  cmake['drvPath'] = 'cmake.drv'
  cmake['dependencies'] = []
  graph['cmake.drv'] = cmake
  root = graph['root.drv']
  assert isinstance(root, dict)
  root['dependencies'] = ['depdemo.drv', 'cmake.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert '  inputs=(\n    nix_depdemo,\n  ),' in root_module
  assert 'nix_cmake' not in root_module
  assert not (repo / 'src/sods_packages/imported/nix_cmake.py').exists()
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert 'cmake' not in manifest


def test_build_hook_dependency_is_skipped(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A setup hook in the closure must not retire a real package.'''
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  hook = dict(_payload('cabal-pkg-config-version-hook'))
  hook['packageKind'] = 'hook'
  hook['drvPath'] = 'cabal-hook.drv'
  hook['dependencies'] = []
  graph['cabal-hook.drv'] = hook
  root = graph['root.drv']
  assert isinstance(root, dict)
  root['dependencies'] = ['depdemo.drv', 'cabal-hook.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert '  inputs=(\n    nix_depdemo,\n  ),' in root_module
  assert 'cabal' not in root_module
  assert not (
    repo / 'src/sods_packages/imported/nix_cabal_pkg_config_version_hook.py'
  ).exists()
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert 'cabal-pkg-config-version-hook' not in manifest
  assert not (repo / 'imports/queue/nix/demo.json').exists()


def test_dependency_with_different_version_gets_versioned_name(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'depdemo': {
          'attr': 'dependency:old.drv',
          'module': 'nix_depdemo',
          'variable': 'nix_depdemo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  modules = repo / 'src' / 'sods_packages' / 'imported'
  modules.mkdir(parents=True)
  (modules / 'nix_depdemo.py').write_text(
    'from sods.pkgs.origin import origin\n'
    'from sods.pkgs.package import package\n'
    'nix_depdemo = package(\n'
    "  name='depdemo',\n"
    "  version='1.0',\n"
    "  source=origin(name='source', sha256=SHA, url='https://example.test/depdemo-1.0.tar.gz'),\n"
    ')\n'.replace('SHA', repr(SHA)),
    encoding='utf-8',
  )
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = dict(graph['depdemo.drv'])
  dependency['name'] = 'depdemo-2.0'
  dependency['version'] = '2.0'
  dependency['source'] = {
    **dependency['source'],
    'name': 'depdemo-2.0.tar.gz',
    'url': 'https://example.test/depdemo-2.0.tar.gz',
    'sha256': 'c' * 64,
  }
  graph['depdemo.drv'] = dependency
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (modules / 'nix_demo.py').read_text(encoding='utf-8')
  assert (
    'from sods_packages.imported.nix_depdemo_2_0 import nix_depdemo_2_0' in root_module
  )
  assert '    nix_depdemo_2_0,\n' in root_module
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert set(manifest) == {'demo', 'depdemo', 'depdemo-2.0'}
  assert manifest['depdemo']['module'] == 'nix_depdemo'
  assert manifest['depdemo-2.0']['module'] == 'nix_depdemo_2_0'


def test_duplicate_dependency_names_reuse_first_planned_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  variant = dict(dependency)
  variant['drvPath'] = 'variant.drv'
  variant['dependencies'] = ['root.drv']
  graph['variant.drv'] = variant
  root = graph['root.drv']
  assert isinstance(root, dict)
  root['dependencies'] = ['depdemo.drv', 'variant.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'summary: 1 imported, 0 queued' in output
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert root_module.count('from sods_packages.imported.nix_depdemo') == 1
  assert root_module.count('    nix_depdemo,\n') == 1
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert set(manifest) == {'demo', 'depdemo'}
  assert manifest['depdemo']['attr'] == 'dependency:depdemo.drv'


def test_descendant_duplicate_name_reuses_completed_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  variant = dict(_payload('depdemo'))
  variant['drvPath'] = 'variant.drv'
  variant['dependencies'] = []
  wrapper = dict(_payload('depdemo'))
  wrapper['drvPath'] = 'depdemo.drv'
  wrapper['dependencies'] = ['variant.drv']
  graph['depdemo.drv'] = wrapper
  graph['variant.drv'] = variant
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'summary: 1 imported, 0 queued' in output
  dependency_module = (repo / 'src/sods_packages/imported/nix_depdemo.py').read_text(
    encoding='utf-8'
  )
  assert 'from sods_packages.imported.nix_depdemo' not in dependency_module
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert '  inputs=(\n    nix_depdemo,\n  ),' in root_module
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert manifest['depdemo']['attr'] == 'dependency:variant.drv'


def test_dependency_duplicating_root_package_name_reuses_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = _payload('demo')
  dependency['drvPath'] = 'depdemo.drv'
  dependency['dependencies'] = []
  graph['depdemo.drv'] = dependency
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'summary: 1 imported, 0 queued' in output
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'inputs=' not in root_module
  assert not (repo / 'src/sods_packages/imported/nix_depdemo.py').exists()
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert set(manifest) == {'demo'}
  assert manifest['demo']['attr'] == 'demo'


def test_root_duplicate_via_dependency_chain_reuses_deeper_variant(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  variant = _payload('demo')
  variant['drvPath'] = 'variant.drv'
  variant['dependencies'] = []
  dependency = _payload('depdemo')
  dependency['drvPath'] = 'depdemo.drv'
  dependency['dependencies'] = ['variant.drv']
  graph['depdemo.drv'] = dependency
  graph['variant.drv'] = variant
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'summary: 1 imported, 0 queued' in output
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'inputs=' not in root_module
  dependency_module = (repo / 'src/sods_packages/imported/nix_depdemo.py').read_text(
    encoding='utf-8'
  )
  assert '  inputs=(\n    nix_demo,\n  ),' in dependency_module
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert set(manifest) == {'demo', 'depdemo'}
  assert manifest['demo']['attr'] == 'demo'
  assert manifest['depdemo']['attr'] == 'dependency:depdemo.drv'


def test_dependency_reuses_builtin_package_by_name(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  builtin = _payload('hello')
  builtin['drvPath'] = 'hello.drv'
  builtin['dependencies'] = []
  graph['hello.drv'] = builtin
  root = graph['root.drv']
  assert isinstance(root, dict)
  root['dependencies'] = ['hello.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'from sods.pkgs import hello' in root_module
  assert '  inputs=(\n    hello,\n  ),' in root_module
  assert not (repo / 'src/sods_packages/imported/nix_hello.py').exists()
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert set(manifest) == {'demo'}


def test_python_dependency_graph_uses_host_toolchain(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  metadata['buildSystem'] = 'setuptools'
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'setuptools_build_system' in root_module
  assert 'inputs=' not in root_module
  assert not (repo / 'src/sods_packages/imported/nix_depdemo.py').exists()


def test_fetchurl_dependency_graph_uses_host_fetch(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  metadata['buildSystem'] = 'fetchurl'
  metadata['source'] = {
    'name': 'demo-1.0.tar.gz',
    'url': 'https://example.test/demo-1.0.tar.gz',
    'urls': [],
    'sha256': SHA,
    'outputHashMode': 'flat',
    'rev': '',
  }
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'fixed_origin=origin(' in root_module
  assert 'inputs=' not in root_module
  assert 'build_system=' not in root_module
  assert not (repo / 'src/sods_packages/imported/nix_depdemo.py').exists()


def test_cargo_dependency_graph_uses_host_toolchain(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  metadata['buildSystem'] = 'cargo'
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'cargo_build_system' in root_module
  assert 'inputs=' not in root_module
  assert not (repo / 'src/sods_packages/imported/nix_depdemo.py').exists()


def _existing_setuptools_module(name: str) -> str:
  return '\n'.join(
    [
      '# Generated by tools/nix_import.py; do not edit.',
      'from __future__ import annotations',
      '',
      'from sods.pkgs import zstd',
      'from sods.pkgs.buildsystems import setuptools_build_system',
      'from sods.pkgs.origin import origin',
      'from sods.pkgs.package import package',
      '',
      f'nix_{name} = package(',
      f"  name='{name}',",
      "  version='1.0',",
      '  source=origin(',
      f"    name='{name}-1.0.tar.gz',",
      f'    sha256={SHA!r},',
      f"    url='https://example.test/{name}-1.0.tar.gz',",
      '  ),',
      '  build_system=setuptools_build_system,',
      '  inputs=(',
      '    zstd,',
      '  ),',
      '  impure_host_toolchain=True,',
      "  synopsis='Demo package',",
      "  home_page='https://example.test/demo',",
      "  license='MIT',",
      ')',
      '',
    ]
  )


def _write_dependency_manifest(
  repo: Path, entries: dict[str, tuple[str, str, str]]
) -> Path:
  manifest_path = repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(
      {
        name: {
          'attr': attr,
          'module': module,
          'variable': module,
          'nixpkgs_rev': rev,
        }
        for name, (attr, module, rev) in entries.items()
      },
      indent=2,
    )
    + '\n',
    encoding='utf-8',
  )
  return manifest_path


def _host_toolchain_graph_metadata(
  name: str, build_system: str = 'setuptools'
) -> dict[str, object]:
  metadata = _payload(name, build_system=build_system)
  root_node = dict(metadata)
  root_node['drvPath'] = f'{name}.drv'
  root_node['dependencies'] = []
  metadata['drvPath'] = f'{name}.drv'
  metadata['dependencyGraph'] = {f'{name}.drv': root_node}
  return metadata


def test_canonical_attr_keeps_dependency_imported_host_toolchain_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A pyproject/cargo module imported from a graph keeps its inputs.

  The canonical attribute of a package first imported as another package's
  dependency must not re-render the module as a host-toolchain root: that
  render has no inputs and would strip the inputs the graph render added.
  '''
  repo = tmp_path / 'repo'
  manifest_path = _write_dependency_manifest(
    repo, {'depdemo': ('dependency:depdemo.drv', 'nix_depdemo', REV)}
  )
  modules = repo / 'src' / 'sods_packages' / 'imported'
  modules.mkdir(parents=True)
  original = _existing_setuptools_module('depdemo')
  module = modules / 'nix_depdemo.py'
  module.write_text(original, encoding='utf-8')
  metadata = _host_toolchain_graph_metadata('depdemo')
  tool, targets, metadata_dir = _setup(tmp_path, ['depdemo'], {'depdemo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  assert module.read_text(encoding='utf-8') == original
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['depdemo']['attr'] == 'depdemo'
  assert manifest['depdemo']['module'] == 'nix_depdemo'
  assert not (repo / 'imports/queue/nix/depdemo.json').exists()


def test_canonical_attr_rerenders_stale_dependency_host_toolchain_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A stale dependency import is updated from its graph, keeping inputs.'''
  repo = tmp_path / 'repo'
  manifest_path = _write_dependency_manifest(
    repo, {'depdemo': ('dependency:depdemo.drv', 'nix_depdemo', 'c' * 40)}
  )
  modules = repo / 'src' / 'sods_packages' / 'imported'
  modules.mkdir(parents=True)
  module = modules / 'nix_depdemo.py'
  module.write_text(_existing_setuptools_module('depdemo'), encoding='utf-8')
  metadata = _host_toolchain_graph_metadata('depdemo')
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = _payload('helper')
  dependency['drvPath'] = 'helper.drv'
  dependency['dependencies'] = []
  graph['helper.drv'] = dependency
  root_node = graph['depdemo.drv']
  assert isinstance(root_node, dict)
  root_node['dependencies'] = ['helper.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['depdemo'], {'depdemo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert 'from sods_packages.imported.nix_helper import nix_helper' in text
  assert '  inputs=(\n    nix_helper,\n  ),' in text
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['depdemo']['attr'] == 'depdemo'
  assert manifest['depdemo']['nixpkgs_rev'] == REV
  assert manifest['helper']['attr'] == 'dependency:helper.drv'


def test_dependency_failure_queues_root_without_writing_modules(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  dependency['buildSystem'] = 'waf'
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'queued demo -> imports/queue/nix/demo.json' in capsys.readouterr().out
  assert not (repo / 'src/sods_packages/imported/nix_demo.py').exists()
  assert not (repo / 'src/sods_packages/imported/nix_depdemo.py').exists()
  queue = json.loads((repo / 'imports/queue/nix/demo.json').read_text(encoding='utf-8'))
  assert 'unsupported build system: waf' in queue['error']
  assert queue['error'] == 'demo: dependency: depdemo: unsupported build system: waf'


def test_dependency_source_failure_queues_root_with_attribution(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  dependency['source'] = {
    'name': 'depdemo-1.0.tar.gz',
    'url': 'lp:depdemo',
    'urls': [],
    'sha256': SHA,
    'outputHashMode': 'flat',
    'rev': '',
  }
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  capsys.readouterr()
  queue = json.loads((repo / 'imports/queue/nix/demo.json').read_text(encoding='utf-8'))
  assert queue['status'] == 'source-unavailable'
  assert (
    queue['error'] == 'demo: dependency: depdemo: unsupported source URL: lp:depdemo'
  )


def test_dependency_cycle_is_queued(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  dependency['dependencies'] = ['root.drv']
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'queued demo -> imports/queue/nix/demo.json' in output
  assert 'dependency cycle' in output
  assert not (repo / 'src/sods_packages/imported/nix_demo.py').exists()


def test_dependency_cycle_through_existing_module_is_queued(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  '''A dependency whose existing module imports the root queues the root.

  ``lutok`` lists ``kyua`` as a test dependency while the already imported
  ``kyua`` module imports ``lutok``; rendering ``lutok`` with that input made
  the generated package registry unimportable.
  '''
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  graph['other.drv'] = {
    **_payload('other'),
    'drvPath': 'other.drv',
    'dependencies': [],
  }
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  dependency['dependencies'] = ['other.drv']
  _write_existing_module(
    repo,
    'depdemo',
    'from sods_packages.imported.nix_other import nix_other\n',
  )
  _write_existing_module(
    repo,
    'other',
    'from sods_packages.imported.nix_demo import nix_demo\n',
  )
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo', 'other']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'queued demo -> imports/queue/nix/demo.json' in output
  assert (
    'dependency cycle: nix_demo imports nix_depdemo which imports nix_demo' in output
  )
  assert not (repo / 'src/sods_packages/imported/nix_demo.py').exists()


def test_failed_attr_of_an_imported_package_is_aliased_not_queued(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'demo': {
          'attr': 'demo-bin',
          'module': 'nix_demo',
          'variable': 'nix_demo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  module_path = repo / 'src/sods_packages/imported/nix_demo.py'
  module_path.parent.mkdir(parents=True)
  module_path.write_text('# hand-written\n', encoding='utf-8')
  queue_path = repo / 'imports/queue/nix/demo_43.json'
  queue_path.parent.mkdir(parents=True)
  queue_path.write_text('{}\n', encoding='utf-8')
  # A versioned sibling of an imported package: the eval payload names the
  # imported package, so triage would only rediscover it.
  sibling = _payload('demo')
  sibling['attr'] = 'demo'
  sibling['name'] = 'demo-43.8'
  sibling['version'] = '43.8'
  tool, targets, metadata = _setup(tmp_path, ['demo_43'], {'demo_43': sibling})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'imported demo_43 -> src/sods_packages/imported/nix_demo.py' in output
  assert 'summary: 1 imported, 0 queued' in output
  assert not queue_path.exists()
  assert module_path.read_text(encoding='utf-8') == '# hand-written\n'
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert set(manifest) == {'demo'}
  assert manifest['demo']['attr'] == 'demo-bin'
  assert manifest['demo']['aliases'] == ['demo_43']


def test_failed_attr_of_an_imported_package_needs_matching_identity(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'demo': {
          'attr': 'demo',
          'module': 'nix_demo',
          'variable': 'nix_demo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  # The eval payload does not name ``demo`` as the package identity, so a
  # plain pname match must not alias this attr to the imported package.
  unrelated = _payload('demo', build_system='waf')
  unrelated['attr'] = 'demo-other'
  tool, targets, metadata = _setup(tmp_path, ['demo_other'], {'demo_other': unrelated})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'queued demo_other -> imports/queue/nix/demo_other.json' in output
  queue = json.loads(
    (repo / 'imports/queue/nix/demo_other.json').read_text(encoding='utf-8')
  )
  assert queue['status'] == 'needs-triage'
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert 'aliases' not in manifest['demo']


def test_renamed_alias_reuses_the_existing_package(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'demo': {
          'attr': 'demo',
          'module': 'nix_demo',
          'variable': 'nix_demo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  module_path = repo / 'src' / 'sods_packages' / 'imported' / 'nix_demo.py'
  module_path.parent.mkdir(parents=True)
  module_path.write_text('# hand-written\n', encoding='utf-8')
  queue_path = repo / 'imports' / 'queue' / 'nix' / '86Box.json'
  queue_path.parent.mkdir(parents=True)
  queue_path.write_text('{}\n', encoding='utf-8')
  alias = _payload('demo')
  alias['aliasOf'] = 'demo'
  tool, targets, metadata = _setup(tmp_path, ['_86Box'], {'86Box': alias})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert 'imported _86Box -> src/sods_packages/imported/nix_demo.py' in output
  assert 'summary: 1 imported, 0 queued' in output
  assert not queue_path.exists()
  assert module_path.read_text(encoding='utf-8') == '# hand-written\n'
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert set(manifest) == {'demo'}
  assert manifest['demo']['attr'] == 'demo'
  assert manifest['demo']['aliases'] == ['_86Box']


def test_package_alias_reuses_existing_package_before_graph_planning(
  tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'demo': {
          'attr': 'SDL',
          'module': 'nix_demo',
          'variable': 'nix_demo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  module_path = repo / 'src' / 'sods_packages' / 'imported' / 'nix_demo.py'
  module_path.parent.mkdir(parents=True)
  module_path.write_text('# hand-written\n', encoding='utf-8')
  queue_path = repo / 'imports' / 'queue' / 'nix' / 'Demo_compat.json'
  queue_path.parent.mkdir(parents=True)
  queue_path.write_text('{}\n', encoding='utf-8')
  metadata = _graph_metadata()
  tool, targets, metadata_dir = _setup(
    tmp_path, ['Demo_compat'], {'Demo_compat': metadata}
  )
  monkeypatch.setattr(tool, 'MAX_DEPENDENCY_PACKAGES', 1)  # type: ignore[attr-defined]
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'imported Demo_compat -> src/sods_packages/imported/nix_demo.py' in output
  assert 'summary: 1 imported, 0 queued' in output
  assert not queue_path.exists()
  assert module_path.read_text(encoding='utf-8') == '# hand-written\n'
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert set(manifest) == {'demo'}
  assert manifest['demo']['attr'] == 'SDL'
  assert manifest['demo']['aliases'] == ['Demo_compat']


def test_dependency_graph_limit_is_queued(
  tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  monkeypatch.setattr(tool, 'MAX_DEPENDENCY_PACKAGES', 1)  # type: ignore[attr-defined]
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'queued demo -> imports/queue/nix/demo.json' in output
  assert 'dependency graph has 2 packages' in output


def test_existing_dependency_skips_its_large_subgraph(
  tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  manifest_path = repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'depdemo': {
          'attr': 'depdemo',
          'module': 'nix_depdemo',
          'variable': 'nix_depdemo',
          'nixpkgs_rev': REV,
        }
      }
    ),
    encoding='utf-8',
  )
  module_path = repo / 'src' / 'sods_packages' / 'imported' / 'nix_depdemo.py'
  module_path.parent.mkdir(parents=True)
  module_path.write_text('# hand-written\n', encoding='utf-8')
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency = graph['depdemo.drv']
  assert isinstance(dependency, dict)
  extra_one = dict(_payload('extra-one'))
  extra_one['drvPath'] = 'extra-one.drv'
  extra_one['dependencies'] = ['extra-two.drv']
  extra_two = dict(_payload('extra-two'))
  extra_two['drvPath'] = 'extra-two.drv'
  extra_two['dependencies'] = []
  dependency['dependencies'] = ['extra-one.drv']
  graph['extra-one.drv'] = extra_one
  graph['extra-two.drv'] = extra_two
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  monkeypatch.setattr(tool, 'MAX_DEPENDENCY_PACKAGES', 1)  # type: ignore[attr-defined]
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  output = capsys.readouterr().out
  assert 'imported demo -> src/sods_packages/imported/nix_demo.py' in output
  assert 'summary: 1 imported, 0 queued' in output
  root_module = (repo / 'src' / 'sods_packages' / 'imported' / 'nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert 'from sods_packages.imported.nix_depdemo import nix_depdemo' in root_module
  assert module_path.read_text(encoding='utf-8') == '# hand-written\n'
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert set(manifest) == {'depdemo', 'demo'}


def _collision_cpp_module() -> str:
  return '\n'.join(
    [
      '# Generated by tools/nix_import.py; do not edit.',
      'from __future__ import annotations',
      '',
      'from sods.pkgs.buildsystems import gnu_build_system',
      'from sods.pkgs.origin import origin',
      'from sods.pkgs.package import package',
      '',
      'nix_demo_c = package(',
      "  name='demo-c++',",
      "  version='1.0',",
      '  source=origin(',
      "    name='demo-c++-1.0.tar.gz',",
      f'    sha256={SHA!r},',
      "    url='https://example.test/demo-c++-1.0.tar.gz',",
      '  ),',
      '  build_system=gnu_build_system,',
      '  impure_host_toolchain=True,',
      "  synopsis='C++ library',",
      "  home_page='https://example.test/demo-c++',",
      "  license='Apache-2.0',",
      ')',
      '',
    ]
  )


def _collision_manifest() -> dict[str, object]:
  return {
    'demo-c++': {
      'attr': 'demo-cpp',
      'module': 'nix_demo_c',
      'variable': 'nix_demo_c',
      'nixpkgs_rev': REV,
    }
  }


def _collision_digest_module() -> str:
  return 'nix_demo_c_' + hashlib.sha256(b'demo-c').hexdigest()[:8]


def test_root_module_slug_collision_keeps_other_package_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  existing = _write_existing_module(repo, 'demo_c', _collision_cpp_module())
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_collision_manifest(), indent=2) + '\n', encoding='utf-8'
  )
  tool, targets, metadata_dir = _setup(
    tmp_path, ['demo-c'], {'demo_c': _payload('demo-c')}
  )
  # The installed package set may provide these fixture names; keep the test
  # independent of whatever package sets the environment has installed.
  monkeypatch.setattr(tool, 'PACKAGES', {})  # type: ignore[attr-defined]
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  module = _collision_digest_module()
  output = capsys.readouterr().out
  assert f'imported demo-c -> src/sods_packages/imported/{module}.py' in output
  assert existing.read_text(encoding='utf-8') == _collision_cpp_module()
  new_path = repo / 'src/sods_packages/imported' / f'{module}.py'
  assert new_path.is_file()
  assert "  name='demo-c'," in new_path.read_text(encoding='utf-8')
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['demo-c++']['module'] == 'nix_demo_c'
  assert manifest['demo-c']['module'] == module
  registry = (repo / 'src/sods_packages/__init__.py').read_text(encoding='utf-8')
  assert 'from sods_packages.imported.nix_demo_c import nix_demo_c' in registry
  assert f'from sods_packages.imported.{module} import {module}' in registry
  assert "('demo-c', " + module + ')' in registry
  assert "('demo-c++', nix_demo_c)" in registry


def _collision_graph_metadata(root_name: str = 'demo') -> dict[str, object]:
  root = _payload(root_name)
  root_node = dict(root)
  root_node['drvPath'] = 'root.drv'
  root_node['dependencies'] = ['demo-c.drv']
  dependency = _payload('demo-c')
  dependency_node = dict(dependency)
  dependency_node['drvPath'] = 'demo-c.drv'
  dependency_node['dependencies'] = []
  root['drvPath'] = 'root.drv'
  root['dependencyGraph'] = {
    'root.drv': root_node,
    'demo-c.drv': dependency_node,
  }
  return root


def test_dependency_module_slug_collision_gets_unique_module(
  tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  existing = _write_existing_module(repo, 'demo_c', _collision_cpp_module())
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_collision_manifest(), indent=2) + '\n', encoding='utf-8'
  )
  tool, targets, metadata_dir = _setup(
    tmp_path, ['demo'], {'demo': _collision_graph_metadata()}
  )
  # The installed package set may provide these fixture names; keep the test
  # independent of whatever package sets the environment has installed.
  monkeypatch.setattr(tool, 'PACKAGES', {})  # type: ignore[attr-defined]
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  module = _collision_digest_module()
  assert existing.read_text(encoding='utf-8') == _collision_cpp_module()
  assert (repo / 'src/sods_packages/imported' / f'{module}.py').is_file()
  root_module = (repo / 'src/sods_packages/imported/nix_demo.py').read_text(
    encoding='utf-8'
  )
  assert f'from sods_packages.imported.{module} import {module}' in root_module
  assert f'  inputs=(\n    {module},\n  ),' in root_module
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['demo-c']['attr'] == 'dependency:demo-c.drv'
  assert manifest['demo-c']['module'] == module
  assert manifest['demo-c++']['module'] == 'nix_demo_c'


def test_refresh_leaves_module_owned_by_another_package_alone(
  tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  existing = _write_existing_module(repo, 'demo_c', _collision_cpp_module())
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_collision_manifest(), indent=2) + '\n', encoding='utf-8'
  )
  metadata = _collision_graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  node = graph['demo-c.drv']
  assert isinstance(node, dict)
  node['buildSystem'] = 'openssl'
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  # The installed package set may provide these fixture names; keep the test
  # independent of whatever package sets the environment has installed.
  monkeypatch.setattr(tool, 'PACKAGES', {})  # type: ignore[attr-defined]
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert existing.read_text(encoding='utf-8') == _collision_cpp_module()
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert tool._refresh_build_systems(repo, metadata, manifest) == []  # type: ignore[attr-defined]


def test_stale_build_system_refresh_skips_other_variant(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['buildSystem'] = 'openssl'
  dependency_node['version'] = '2.0'
  dependency_node['name'] = 'depdemo-2.0'
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  canonical = module.read_text(encoding='utf-8')
  assert '  build_system=gnu_build_system,' in canonical
  assert 'openssl_build_system' not in canonical
  variant = (repo / 'src/sods_packages/imported/nix_depdemo_2_0.py').read_text(
    encoding='utf-8'
  )
  assert '  build_system=openssl_build_system,' in variant


def test_stale_check_skip_refresh_skips_other_variant(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['doCheck'] = False
  dependency_node['version'] = '2.0'
  dependency_node['name'] = 'depdemo-2.0'
  module = _write_existing_module(repo, 'depdemo', _existing_gnu_module('depdemo'))
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  canonical = module.read_text(encoding='utf-8')
  assert 'phases=' not in canonical
  variant = (repo / 'src/sods_packages/imported/nix_depdemo_2_0.py').read_text(
    encoding='utf-8'
  )
  assert "  phases=gnu_build_system.phases.skip('check')," in variant


def test_stale_dependency_module_gains_license_metadata(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['license'] = 'MIT OR Apache-2.0'
  dependency_node['licenseFree'] = True
  stale = _existing_gnu_module('depdemo').replace(
    "  license='MIT',\n", "  license='',\n"
  )
  module = _write_existing_module(repo, 'depdemo', stale)
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool, targets, metadata_dir = _setup(tmp_path, ['demo'], {'demo': metadata})
  assert _run(tool, tmp_path, targets, metadata_dir, repo) == 0
  assert 'summary: 1 imported, 0 queued' in capsys.readouterr().out
  text = module.read_text(encoding='utf-8')
  assert "  license='MIT OR Apache-2.0',\n" in text
  assert "  license_free=True,\n  synopsis='Demo package',\n" in text
  compile(text, 'nix_depdemo.py', 'exec')
  # A second pass over the refreshed graph is a no-op.
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert tool._refresh_licenses(repo, metadata, manifest) == []  # type: ignore[attr-defined]
  assert module.read_text(encoding='utf-8') == text


def test_license_refresh_keeps_known_license_and_hand_edited_modules(
  tmp_path: Path,
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  metadata = _graph_metadata()
  graph = metadata['dependencyGraph']
  assert isinstance(graph, dict)
  dependency_node = graph['depdemo.drv']
  assert isinstance(dependency_node, dict)
  dependency_node['license'] = ''
  custom = _write_existing_module(
    repo, 'depdemo', _existing_gnu_module('depdemo', header=False)
  )
  manifest_path = repo / 'imports/nix/imported.json'
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(_manifest_with_dependencies(['depdemo']), indent=2) + '\n',
    encoding='utf-8',
  )
  tool = _load_tool()
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert tool._refresh_licenses(repo, metadata, manifest) == []  # type: ignore[attr-defined]
  assert custom.read_text(encoding='utf-8') == _existing_gnu_module(
    'depdemo', header=False
  )
