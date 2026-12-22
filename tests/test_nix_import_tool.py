'''Tests for tools/nix_import.py.'''

from __future__ import annotations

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
  bad = _payload('bad', build_system='meson')
  tool, targets, metadata = _setup(tmp_path, ['bad'], {'bad': bad})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued bad -> imports/queue/nix/bad.json: bad: unsupported build system: meson'
    in output
  )
  queue_file = repo / 'imports/queue/nix/bad.json'
  queue = json.loads(queue_file.read_text(encoding='utf-8'))
  assert queue['attr'] == 'bad'
  assert queue['nixpkgs_rev'] == REV
  assert queue['status'] == 'needs-triage'
  assert queue['error'] == 'bad: unsupported build system: meson'
  assert queue['metadata'] == bad
  assert not (repo / 'src/sods_packages/imported/nix_bad.py').exists()


def test_evaluation_failure_is_queued(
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
  assert queue['error'] == 'nix package not found: broken'
  assert queue['metadata'] is None


def test_core_name_collision_is_queued(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  tool, targets, metadata = _setup(tmp_path, ['hello'], {'hello': _payload('hello')})
  assert _run(tool, tmp_path, targets, metadata, repo) == 0
  output = capsys.readouterr().out
  assert (
    'queued hello -> imports/queue/nix/hello.json: package name already exists: hello'
    in output
  )
  assert (repo / 'imports/queue/nix/hello.json').is_file()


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
  assert (
    'imported demo-beta -> src/sods_packages/imported/nix_demo_beta.py' in output
  )
  assert 'summary: 2 imported, 0 queued' in output
  manifest = json.loads(
    (repo / 'imports/nix/imported.json').read_text(encoding='utf-8')
  )
  assert manifest['demo']['attr'] == 'demo-stable'
  assert manifest['demo-beta']['attr'] == 'demo-beta'
  assert not (repo / 'imports/queue/nix/demo_beta.json').exists()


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
