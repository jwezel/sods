'''Tests for tools/nix_triage.py.'''

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parents[1]


def _load_tool() -> ModuleType:
  path = ROOT / 'tools' / 'nix_triage.py'
  spec = importlib.util.spec_from_file_location('nix_triage_tool', path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules['nix_triage_tool'] = module
  spec.loader.exec_module(module)
  return module


def _entry(path: Path, attr: str, **extra: object) -> Path:
  data: dict[str, object] = {
    'attr': attr,
    'error': f'{attr}: failed',
    'metadata': None,
    'nixpkgs_rev': 'a' * 40,
    'status': 'needs-triage',
  }
  data.update(extra)
  path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')
  return path


def test_select_next_entry_skips_done_attempted_and_corrupt(tmp_path: Path) -> None:
  tool = _load_tool()
  queue = tmp_path / 'queue'
  queue.mkdir()
  _entry(queue / 'b.json', 'b', attempts=1)
  _entry(queue / 'a.json', 'a', attempts=0)
  _entry(queue / 'done.json', 'done', status='needs-human')
  _entry(queue / 'max.json', 'max', attempts=3)
  (queue / 'broken.json').write_text('{bad', encoding='utf-8')
  selected = tool.select_next_entry(queue, max_attempts=3)  # type: ignore[attr-defined]
  assert selected is not None
  assert selected.attr == 'a'


def test_record_failure_increments_and_marks_needs_human(tmp_path: Path) -> None:
  tool = _load_tool()
  path = _entry(tmp_path / 'x.json', 'x', attempts=2)
  entry = tool.select_next_entry(tmp_path, max_attempts=5)  # type: ignore[attr-defined]
  assert entry is not None
  updated = tool.record_failure(entry, 'build failed', 3)  # type: ignore[attr-defined]
  assert updated['attempts'] == 3
  assert updated['status'] == 'needs-human'
  assert updated['last_triage_error'] == 'build failed'
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['attempts'] == 3


def test_build_prompt_substitutes_queue_and_paths(tmp_path: Path) -> None:
  tool = _load_tool()
  queue_dir = tmp_path / 'sods-packages' / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'demo.json', 'demo')
  entry = tool.select_next_entry(queue_dir)  # type: ignore[attr-defined]
  assert entry is not None
  template = 'attr={{ATTR}} file={{QUEUE_FILE}} root={{TRIAGE_ROOT}} venues={{VENV}}'
  text = tool.build_prompt(entry, tmp_path, template)  # type: ignore[attr-defined]
  assert 'attr=demo' in text
  assert str(path) in text
  assert str(tmp_path / 'venv') in text


def test_successful_attempt_removes_queue_and_publishes(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  record = {'pushed': []}

  class FakePublisher:
    def __init__(self, label: str) -> None:
      self.label = label

    def sync(self) -> None:
      return

    def publish(self, message: str) -> bool:
      record['pushed'].append((self.label, message))
      return True

  def fake_hermes(*args: object, **kwargs: object) -> int:
    (paths.outcome_file).write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 0

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      hermes_bin='hermes',
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      publisher_sods=FakePublisher('sods'),
      publisher_packages=FakePublisher('packages'),
    )
    == 0
  )
  assert not (queue_dir / 'demo.json').exists()
  assert any(label == 'packages' for label, _ in record['pushed'])


def test_failed_attempt_records_queue_attempt(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'bad.json', 'bad')
  pushed: list[tuple[str, str]] = []

  class FakePublisher:
    def __init__(self, label: str) -> None:
      self.label = label

    def sync(self) -> None:
      return

    def publish(self, message: str) -> bool:
      pushed.append((self.label, message))
      return True

  def fake_hermes(*args: object, **kwargs: object) -> int:
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      hermes_bin='hermes',
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      publisher_sods=FakePublisher('sods'),
      publisher_packages=FakePublisher('packages'),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['attempts'] == 1
  assert saved['status'] == 'needs-triage'
  assert any(label == 'packages' for label, _ in pushed)
