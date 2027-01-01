'''Tests for tools/nix_triage.py.'''

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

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


def test_unit_start_timeout_covers_worst_case_session() -> None:
  '''The triage unit must not kill a session before it records its outcome.

  The steps inside one session run in sequence with their own subprocess
  timeouts; systemd's TimeoutStartSec has to cover their sum, otherwise a long
  session dies after the build, its result is lost and the same queue entry is
  retried from scratch on every timer tick.
  '''
  tool = _load_tool()
  unit = (ROOT / 'contrib' / 'systemd' / 'sods-nix-triage.service').read_text(
    encoding='utf-8'
  )
  timeouts = dict(
    line.split('=', 1)
    for line in unit.splitlines()
    if line.startswith('TimeoutStartSec=')
  )
  assert 'TimeoutStartSec' in timeouts
  assert int(timeouts['TimeoutStartSec']) >= (
    tool.WORST_CASE_SESSION_SECONDS + 300  # type: ignore[attr-defined]
  )
  assert tool.WORST_CASE_SESSION_SECONDS == (  # type: ignore[attr-defined]
    tool.STORE_PRUNE_TIMEOUT_SECONDS  # type: ignore[attr-defined]
    + tool.IMPORT_RETRY_TIMEOUT_SECONDS  # type: ignore[attr-defined]
    + tool.SESSION_TIMEOUT_SECONDS  # type: ignore[attr-defined]
    + tool.BUILD_VALIDATION_TIMEOUT_SECONDS  # type: ignore[attr-defined]
    + tool.TEST_VALIDATION_TIMEOUT_SECONDS  # type: ignore[attr-defined]
  )


def test_unit_raises_hermes_foreground_timeout_cap() -> None:
  '''Hermes kills a foreground command at its default 600 s cap.

  A dependency-chain `sods build` or the offline test suite regularly runs
  longer, so a session's build dies mid-compile and the entry exhausts its
  budget without a verdict.  The triage unit must raise the Hermes foreground
  cap to the harness's build-validation budget, still inside the session
  budget, and the session budget must fit two such commands: a build killed at
  the cap resumes from the warm store when the same command is re-run inside
  the same session, which is what lets a long dependency chain finish instead
  of dying at the session budget mid-build on every attempt.
  '''
  tool = _load_tool()
  unit = (ROOT / 'contrib' / 'systemd' / 'sods-nix-triage.service').read_text(
    encoding='utf-8'
  )
  caps = [
    int(line.split('TERMINAL_MAX_FOREGROUND_TIMEOUT=', 1)[1])
    for line in unit.splitlines()
    if line.startswith('Environment=TERMINAL_MAX_FOREGROUND_TIMEOUT=')
  ]
  assert len(caps) == 1
  assert caps[0] >= tool.BUILD_VALIDATION_TIMEOUT_SECONDS  # type: ignore[attr-defined]
  assert caps[0] <= tool.SESSION_TIMEOUT_SECONDS  # type: ignore[attr-defined]
  assert 2 * caps[0] <= tool.SESSION_TIMEOUT_SECONDS  # type: ignore[attr-defined]


def test_triage_prompt_and_skill_name_the_raised_command_timeout() -> None:
  '''The session must know long commands need the raised command timeout.

  The prompt and skill tell the agent to give long builds and the offline test
  suite the unit's raised timeout and to re-run a timed-out command so it
  continues from the store instead of starting over.
  '''
  prompt = ' '.join(
    (ROOT / 'contrib' / 'hermes' / 'nix-triage-prompt.md')
    .read_text(encoding='utf-8')
    .split()
  )
  skill = ' '.join(
    (ROOT / 'contrib' / 'hermes' / 'skills' / 'sods-nix-triage' / 'SKILL.md')
    .read_text(encoding='utf-8')
    .split()
  )
  for text in (prompt, skill):
    assert '1800 seconds' in text
    assert 'keeps the dependencies it already built' in text
    assert 're-run the same command' in text


def test_triage_prompt_and_skill_write_outcome_before_long_builds() -> None:
  '''A session killed at its time budget must still leave its progress notes.

  Hermes is killed at the session budget without running any final step, so a
  session that only writes outcome.json at the end loses every note about the
  fixes it applied (the harness records a bare "timed out without an outcome").
  Both the prompt and the skill therefore require writing an ``incomplete``
  outcome before a long build starts and refreshing it after each milestone.
  '''
  prompt = ' '.join(
    (ROOT / 'contrib' / 'hermes' / 'nix-triage-prompt.md')
    .read_text(encoding='utf-8')
    .split()
  )
  skill = ' '.join(
    (ROOT / 'contrib' / 'hermes' / 'skills' / 'sods-nix-triage' / 'SKILL.md')
    .read_text(encoding='utf-8')
    .split()
  )
  for text in (prompt, skill):
    assert 'before starting any long-running build' in text
    assert 'refresh it after each milestone' in text
    assert 'killed at its time budget' in text


def test_select_next_entry_skips_done_attempted_and_corrupt(tmp_path: Path) -> None:
  tool = _load_tool()
  queue = tmp_path / 'queue'
  queue.mkdir()
  _entry(queue / 'b.json', 'b', attempts=1)
  _entry(queue / 'a.json', 'a', attempts=0)
  _entry(queue / 'done.json', 'done', status='needs-human')
  _entry(queue / 'darwin.json', 'darwin', status='unsupported-platform')
  _entry(queue / 'dup.json', 'dup', status='already-queued')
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


def test_triage_prompt_mirrors_nix_prefetch_scripts_precedent() -> None:
  '''Nixpkgs-tree fetch scripts must not pull git/mercurial build chains.

  nix-prefetch-git and nix-prefetch-hg have no upstream source and Nixpkgs
  wraps them like nix-prefetch-scripts, which is already imported with only
  bash/coreutils-like inputs.  Adding git or mercurial to `inputs` drags
  perl/python chains into the SODS build that exceed the session budget, so
  the prompt and skill must name the precedent and forbid the VCS inputs.
  '''
  prompt = (ROOT / 'contrib' / 'hermes' / 'nix-triage-prompt.md').read_text(
    encoding='utf-8'
  )
  skill = (
    ROOT / 'contrib' / 'hermes' / 'skills' / 'sods-nix-triage' / 'SKILL.md'
  ).read_text(encoding='utf-8')
  for text in (prompt, skill):
    assert 'nix_nix_prefetch_scripts.py' in text
    assert 'VCS tools' in text
    assert 'nix-prefetch-git' in text


def test_build_prompt_summarizes_dependency_graph(tmp_path: Path) -> None:
  tool = _load_tool()
  queue_dir = tmp_path / 'sods-packages' / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(
    queue_dir / 'demo.json',
    'demo',
    error='demo: dependency graph has 100 packages (limit 128)',
    metadata={
      'attr': 'demo',
      'description': 'Demo package',
      'dependencyGraph': {
        'demo.drv': {'attr': 'demo', 'dependencies': []},
        'dep.drv': {'attr': 'dep', 'dependencies': []},
      },
    },
  )
  entry = tool.select_next_entry(queue_dir)  # type: ignore[attr-defined]
  assert entry is not None
  text = tool.build_prompt(entry, tmp_path, '{{ATTR}}\n{{QUEUE_JSON}}')  # type: ignore[attr-defined]
  assert 'demo: dependency graph has 100 packages (limit 128)' in text
  assert '"attr": "demo"' in text
  assert 'Demo package' in text
  assert 'dep.drv' not in text
  assert '"nodeCount": 2' in text
  assert '"omitted": true' in text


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


class _FakePublisher:
  def __init__(self, label: str, record: list[tuple[str, str]]) -> None:
    self.label = label
    self.record = record

  def sync(self) -> None:
    return

  def publish(self, message: str) -> bool:
    self.record.append((self.label, message))
    return True


class _ResettingPublisher(_FakePublisher):
  '''Publisher whose sync resets the checkout like the real GitPublisher.'''

  def __init__(
    self, label: str, record: list[tuple[str, str]], on_sync: Callable[[], None]
  ) -> None:
    super().__init__(label, record)
    self.on_sync = on_sync

  def sync(self) -> None:
    self.on_sync()


def test_needs_human_outcome_marks_entry_terminal(tmp_path: Path) -> None:
  '''A needs-human outcome retires the entry instead of spending retries.

  The session concluded the package cannot be built within budget; requeueing
  it makes two more Hermes sessions rediscover the same conclusion.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'hopeless.json', 'hopeless')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'needs-human', 'error': 'hopeless needs manual packaging'}),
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
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'needs-human'
  assert saved['attempts'] == 1
  assert saved['last_triage_error'] == 'hopeless needs manual packaging'
  assert ('packages', 'nix-triage: needs-human hopeless') in pushed
  assert tool.select_next_entry(queue_dir) is None  # type: ignore[attr-defined]


def test_incomplete_outcome_keeps_entry_retryable(tmp_path: Path) -> None:
  '''An incomplete outcome spends one attempt and keeps the entry queued.

  A session that exhausted its budget while a long dependency chain was still
  compiling did not prove the package unbuildable, so the entry must stay
  eligible for a retry with the warm build store.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'slow.json', 'slow')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps(
        {
          'status': 'incomplete',
          'error': 'python3 dependency chain still compiling',
        }
      ),
      encoding='utf-8',
    )
    return 0

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      hermes_bin='hermes',
      max_attempts=2,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'needs-triage'
  assert saved['attempts'] == 1
  assert saved['last_triage_error'] == 'python3 dependency chain still compiling'
  assert ('packages', 'nix-triage: record failed attempt for slow') in pushed
  entry = tool.select_next_entry(queue_dir, max_attempts=2)  # type: ignore[attr-defined]
  assert entry is not None
  assert entry.attr == 'slow'


def test_incomplete_outcome_never_spends_last_attempt(tmp_path: Path) -> None:
  '''A budget-exhausted session must not retire a buildable queue entry.

  With two of three attempts spent, another ``incomplete`` outcome has to keep
  the entry queued and selectable so a later session resumes the slow
  dependency chain from the warm build store instead of marking the package
  ``needs-human``.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'slow.json', 'slow', attempts=2)
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'incomplete', 'error': 'still compiling'}),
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
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'needs-triage'
  assert saved['attempts'] == 2
  assert saved['last_triage_error'] == 'still compiling'
  entry = tool.select_next_entry(queue_dir, max_attempts=3)  # type: ignore[attr-defined]
  assert entry is not None
  assert entry.attr == 'slow'


def test_missing_outcome_never_spends_last_attempt(tmp_path: Path) -> None:
  '''A crashed or timed-out session did not retire a buildable entry.

  When Hermes exits without writing outcome.json (timeout, crash, turn limit)
  there is no verdict on the package.  With two of three attempts already
  spent, the entry must stay queued instead of being retired as needs-human.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'slow.json', 'slow', attempts=2)
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    assert not paths.outcome_file.exists()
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
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'needs-triage'
  assert saved['attempts'] == 2
  assert 'without an outcome' in saved['last_triage_error']
  entry = tool.select_next_entry(queue_dir, max_attempts=3)  # type: ignore[attr-defined]
  assert entry is not None
  assert entry.attr == 'slow'


def test_built_outcome_after_timeout_is_validated(tmp_path: Path) -> None:
  '''A session killed at its budget after writing a built outcome still counts.

  A session can run out of time after the package built (for example while it
  writes its summary) and be killed with the timeout exit status.  The built
  tree and outcome.json are already in place, so the result must be validated
  instead of discarding the build and spending a queue attempt.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  pushed: list[tuple[str, str]] = []
  validated: list[str] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 124

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      hermes_bin='hermes',
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: validated.append(package) or True,
      test_validator=lambda: True,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  assert validated == ['demo']
  assert not (queue_dir / 'demo.json').exists()
  assert ('packages', 'nix-triage: buildable demo (demo)') in pushed


def test_failed_validation_after_timeout_still_spends_attempt(tmp_path: Path) -> None:
  '''Validating a timed-out built outcome is the gate, not the outcome alone.

  When the session claims a build but the package does not rebuild, the entry
  keeps its queue entry and spends an attempt exactly like any failed attempt.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'demo.json', 'demo')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo'}),
      encoding='utf-8',
    )
    return 124

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      hermes_bin='hermes',
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: False,
      test_validator=lambda: True,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['attempts'] == 1
  assert saved['status'] == 'needs-triage'


def test_claimed_build_validation_failure_records_validator_detail(
  tmp_path: Path,
) -> None:
  '''A rejected built outcome must carry the validator's reason to the retry.

  Otherwise the queue entry only says "hermes failed (exit 0) or build
  validation failed" and the next session has to rediscover the build error
  that rejected the session's work.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'demo.json', 'demo')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo'}),
      encoding='utf-8',
    )
    return 0

  def fake_validator(package: str) -> bool:
    paths.validation_detail_file.write_text(
      'sods build demo exited 1\nerror: install phase: missing npush input',
      encoding='utf-8',
    )
    return False

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      hermes_bin='hermes',
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=fake_validator,
      test_validator=lambda: True,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  error = json.loads(path.read_text(encoding='utf-8'))['last_triage_error']
  assert error.startswith('build validation failed for demo:')
  assert 'missing npush input' in error
  assert 'hermes failed (exit 0)' not in error


def test_claimed_build_test_failure_names_the_offline_suite(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'demo.json', 'demo')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo'}),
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
      test_validator=lambda: False,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  error = json.loads(path.read_text(encoding='utf-8'))['last_triage_error']
  assert error == 'offline test suite failed after validating demo'


def test_default_validator_records_failure_output_and_clears_on_success(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.packages_repo.mkdir(parents=True)

  def failing(command: list[str], **kwargs: object) -> object:
    return types.SimpleNamespace(
      returncode=1, stdout='Building demo\n', stderr='error: missing source\n'
    )

  monkeypatch.setattr(tool.subprocess, 'run', failing)
  assert tool._default_validator(paths, 'demo') is False  # type: ignore[attr-defined]
  detail = paths.validation_detail_file.read_text(encoding='utf-8')
  assert 'sods build demo exited 1' in detail
  assert 'error: missing source' in detail

  def passing(command: list[str], **kwargs: object) -> object:
    return types.SimpleNamespace(returncode=0, stdout='', stderr='')

  monkeypatch.setattr(tool.subprocess, 'run', passing)
  assert tool._default_validator(paths, 'demo') is True  # type: ignore[attr-defined]
  assert not paths.validation_detail_file.exists()


def test_record_failure_incomplete_keeps_entry_selectable(tmp_path: Path) -> None:
  tool = _load_tool()
  path = _entry(tmp_path / 'x.json', 'x', attempts=2)
  entry = tool.select_next_entry(tmp_path, max_attempts=5)  # type: ignore[attr-defined]
  assert entry is not None
  updated = tool.record_failure(  # type: ignore[attr-defined]
    entry, 'still compiling', 3, incomplete=True
  )
  assert updated['attempts'] == 2
  assert updated['status'] == 'needs-triage'
  selected = tool.select_next_entry(tmp_path, max_attempts=3)  # type: ignore[attr-defined]
  assert selected is not None
  assert selected.attr == 'x'


def test_select_next_entry_rotates_saturated_attempts(tmp_path: Path) -> None:
  '''Saturated incomplete entries must rotate by last attempt time.

  Entries whose sessions keep ending ``incomplete`` never spend their last
  attempt, so sorting only by attempts and name retries one entry forever and
  starves the others.
  '''
  tool = _load_tool()
  older = _entry(
    tmp_path / 'alpha.json',
    'alpha',
    attempts=2,
    last_triage_at='2026-12-26T00:00:00Z',
  )
  _entry(
    tmp_path / 'beta.json',
    'beta',
    attempts=2,
    last_triage_at='2026-12-27T00:00:00Z',
  )
  _entry(tmp_path / 'gamma.json', 'gamma', attempts=2)
  selected = tool.select_next_entry(tmp_path, max_attempts=3)  # type: ignore[attr-defined]
  assert selected is not None
  assert selected.attr == 'gamma'
  updated = tool.record_failure(selected, 'still compiling', 3, incomplete=True)  # type: ignore[attr-defined]
  assert updated['attempts'] == 2
  assert isinstance(updated['last_triage_at'], str)
  assert updated['last_triage_at'] != ''
  # The interrupted entry is resumed once before the rotation takes over.
  assert updated['resume'] is True
  resumed = tool.select_next_entry(tmp_path, max_attempts=3)  # type: ignore[attr-defined]
  assert resumed is not None
  assert resumed.attr == 'gamma'
  yielded = tool.record_failure(resumed, 'still compiling', 3, incomplete=True)  # type: ignore[attr-defined]
  assert yielded['resume'] is False
  # gamma was just attempted twice; alpha is now the least recently attempted.
  selected = tool.select_next_entry(tmp_path, max_attempts=3)  # type: ignore[attr-defined]
  assert selected is not None
  assert selected.attr == 'alpha'
  assert older.is_file()


def test_incomplete_entry_resumes_before_rotation(tmp_path: Path) -> None:
  '''An interrupted build continues in the next session before rotating.

  Resuming the same entry keeps its recipe hashes (and therefore the built
  dependency closure) valid; letting another package run in between rebuilds
  the shared base derivations for a few minutes of progress.
  '''
  tool = _load_tool()
  _entry(
    tmp_path / 'alpha.json',
    'alpha',
    attempts=2,
    last_triage_at='2026-12-26T00:00:00Z',
  )
  slow = _entry(tmp_path / 'slow.json', 'slow', attempts=2)
  entry = tool.select_next_entry(tmp_path, max_attempts=3)  # type: ignore[attr-defined]
  assert entry is not None
  assert entry.attr == 'slow'
  first = tool.record_failure(entry, 'still compiling', 3, incomplete=True)  # type: ignore[attr-defined]
  assert first['resume'] is True
  assert tool.select_next_entry(tmp_path, max_attempts=3).attr == 'slow'  # type: ignore[attr-defined]
  second = tool.record_failure(  # type: ignore[attr-defined]
    tool.QueueEntry(path=slow, attr='slow', data=first),  # type: ignore[attr-defined]
    'still compiling',
    3,
    incomplete=True,
  )
  assert second['resume'] is False
  assert tool.select_next_entry(tmp_path, max_attempts=3).attr == 'alpha'  # type: ignore[attr-defined]


def test_real_failure_clears_resume_flag(tmp_path: Path) -> None:
  '''A definite failure must not keep an entry pinned ahead of the rotation.'''
  tool = _load_tool()
  _entry(
    tmp_path / 'alpha.json', 'alpha', attempts=2, last_triage_at='2026-12-26T00:00:00Z'
  )
  path = _entry(tmp_path / 'slow.json', 'slow', attempts=2, resume=True)
  entry = tool.select_next_entry(tmp_path, max_attempts=4)  # type: ignore[attr-defined]
  assert entry is not None
  assert entry.attr == 'slow'
  updated = tool.record_failure(entry, 'build failed', 4)  # type: ignore[attr-defined]
  assert 'resume' not in updated
  assert updated['attempts'] == 3
  assert tool.select_next_entry(tmp_path, max_attempts=4).attr == 'alpha'  # type: ignore[attr-defined]
  assert path.is_file()


def test_record_failure_terminal_status_records_classification(tmp_path: Path) -> None:
  '''A terminal importer status retires the entry under that exact status.'''
  tool = _load_tool()
  path = _entry(tmp_path / 'hook.json', 'hook')
  entry = tool.select_next_entry(tmp_path, max_attempts=3)  # type: ignore[attr-defined]
  assert entry is not None
  updated = tool.record_failure(  # type: ignore[attr-defined]
    entry,
    'hook: Nix build hook (not a standalone package)',
    3,
    status='not-a-package',
  )
  assert updated['status'] == 'not-a-package'
  assert updated['attempts'] == 1
  assert (
    updated['last_triage_error'] == 'hook: Nix build hook (not a standalone package)'
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'not-a-package'
  assert tool.select_next_entry(tmp_path, max_attempts=3) is None  # type: ignore[attr-defined]


def test_terminal_outcome_status_retires_entry(tmp_path: Path) -> None:
  '''A session that confirms an importer terminal classification retires it.

  A triage session can establish that an attr is a Nix setup hook (or an
  unfetchable source, duplicate, ...) and report that status as its outcome.
  Recording it as an ordinary failed attempt would keep a package-less attr in
  the triage loop for another session to rediscover the same conclusion.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'installShellFiles.json', 'installShellFiles')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps(
        {
          'status': 'not-a-package',
          'error': 'install-shell-files: Nix build hook (not a standalone package)',
        }
      ),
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
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'not-a-package'
  assert saved['attempts'] == 1
  assert (
    saved['last_triage_error']
    == 'install-shell-files: Nix build hook (not a standalone package)'
  )
  assert (
    'packages',
    'nix-triage: reclassify installShellFiles (not-a-package)',
  ) in pushed
  assert tool.select_next_entry(queue_dir) is None  # type: ignore[attr-defined]


def test_import_retry_success_skips_hermes_session(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'stale.json', 'stale')
  pushed: list[tuple[str, str]] = []
  hermes_calls: list[str] = []

  def fake_retrier(triage_paths: object, attr: str) -> str:
    path.unlink()
    return 'stale'

  def fake_hermes(*args: object, **kwargs: object) -> int:
    hermes_calls.append('called')
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  assert hermes_calls == []
  assert not path.exists()
  assert ('packages', 'nix-triage: buildable stale (stale)') in pushed


def test_buildable_package_records_target_attr_as_manifest_alias(
  tmp_path: Path,
) -> None:
  '''A triaged attr resolved to an already-imported package must be aliased.

  The importer marks an attr as done only when it is a manifest attribute or
  alias.  A session that builds the existing package under a different
  attribute (for example ``electron`` via the imported ``electron-bin``)
  otherwise leaves the attr pending and the worker re-queues it after every
  success.
  '''
  tool = _load_tool()  # type: ignore[attr-defined]
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  manifest_path = paths.packages_repo / 'imports' / 'nix' / 'imported.json'
  manifest_path.parent.mkdir(parents=True)
  manifest_path.write_text(
    json.dumps(
      {
        'electron': {
          'aliases': ['electron_41-bin'],
          'attr': 'electron-bin',
          'module': 'nix_electron',
          'nixpkgs_rev': 'a' * 40,
          'variable': 'nix_electron',
        }
      },
      indent=2,
      sort_keys=True,
    )
    + '\n',
    encoding='utf-8',
  )
  path = _entry(queue_dir / 'electron.json', 'electron')
  pushed: list[tuple[str, str]] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'electron', 'summary': 'ok'}),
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
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  assert not path.exists()
  manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  assert manifest['electron']['attr'] == 'electron-bin'
  assert manifest['electron']['aliases'] == ['electron', 'electron_41-bin']
  assert ('packages', 'nix-triage: buildable electron (electron)') in pushed


def test_import_retry_build_failure_restores_queue_entry(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'demo.json', 'demo')
  original = path.read_text(encoding='utf-8')
  pushed: list[tuple[str, str]] = []
  hermes_calls: list[str] = []

  def fake_retrier(triage_paths: object, attr: str) -> str:
    path.unlink()
    return 'demo'

  def fake_hermes(*args: object, **kwargs: object) -> int:
    hermes_calls.append('called')
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 0

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}\n{{QUEUE_JSON}}',
      hermes_runner=fake_hermes,
      validator=lambda package: False,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  assert hermes_calls == ['called']
  prompt = paths.prompt_file.read_text(encoding='utf-8')
  assert 'but build validation failed' in prompt
  assert 'demo: failed' not in prompt
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['attempts'] == 1
  assert saved['error'] == (
    'demo: importer retry converts it to demo, but build validation failed'
  )
  assert saved['metadata'] is None
  assert original.startswith('{\n  "attr": "demo"')


def test_import_retry_failure_restores_queue_entry_state(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'bad.json', 'bad', attempts=1)
  pushed: list[tuple[str, str]] = []

  def fake_retrier(triage_paths: object, attr: str) -> None:
    path.write_text(
      json.dumps(
        {
          'attr': 'bad',
          'error': 'bad: still failing',
          'metadata': None,
          'nixpkgs_rev': 'b' * 40,
          'status': 'needs-triage',
        }
      ),
      encoding='utf-8',
    )
    return None

  def fake_hermes(*args: object, **kwargs: object) -> int:
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['attempts'] == 2
  assert saved['error'] == 'bad: still failing'
  assert saved['nixpkgs_rev'] == 'a' * 40


def test_import_retry_failure_prompts_with_refreshed_queue_error(
  tmp_path: Path,
) -> None:
  '''A stale queued error must not reach the session after the retry.

  The retry re-evaluates the attr with the current importer, so its rewritten
  queue entry describes the failure that remains.  Restoring the pre-fix error
  would send the session after a bug that is already fixed.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'stale.json', 'stale')
  pushed: list[tuple[str, str]] = []

  def fake_retrier(triage_paths: object, attr: str) -> str | None:
    path.write_text(
      json.dumps(
        {
          'attr': 'stale',
          'error': 'stale: missing source metadata',
          'metadata': {'buildSystem': 'gnu'},
          'nixpkgs_rev': 'a' * 40,
          'status': 'needs-triage',
        }
      ),
      encoding='utf-8',
    )
    return None

  def fake_hermes(*args: object, **kwargs: object) -> int:
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}\n{{QUEUE_JSON}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  prompt = paths.prompt_file.read_text(encoding='utf-8')
  assert 'stale: missing source metadata' in prompt
  assert 'stale: failed' not in prompt
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['error'] == 'stale: missing source metadata'
  assert saved['metadata'] == {'buildSystem': 'gnu'}
  assert saved['attempts'] == 1
  assert saved['nixpkgs_rev'] == 'a' * 40


def test_import_retry_refresh_survives_failure_checkout_reset(
  tmp_path: Path,
) -> None:
  '''The refreshed queue error must survive the failure-time checkout reset.

  A failed session resets the packages checkout to upstream main, which
  discards the queue entry the importer retry rewrote before the session
  (``imports/queue`` is excluded from the preserved patch).  Recording the
  failure from the reset entry would store the stale error and metadata the
  retry just replaced and hand them to the next session, sending it after an
  already-fixed failure.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'stale.json', 'stale')
  original = path.read_text(encoding='utf-8')
  pushed: list[tuple[str, str]] = []

  def fake_retrier(triage_paths: object, attr: str) -> None:
    path.write_text(
      json.dumps(
        {
          'attr': 'stale',
          'error': 'stale: missing source metadata',
          'metadata': {'buildSystem': 'gnu'},
          'nixpkgs_rev': 'a' * 40,
          'status': 'needs-triage',
        }
      ),
      encoding='utf-8',
    )
    return None

  def fake_hermes(*args: object, **kwargs: object) -> int:
    return 1

  def reset_queue() -> None:
    path.write_text(original, encoding='utf-8')

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_ResettingPublisher('packages', pushed, reset_queue),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['error'] == 'stale: missing source metadata'
  assert saved['metadata'] == {'buildSystem': 'gnu'}
  assert saved['attempts'] == 1


def test_import_retry_conversion_failure_keeps_conversion_hint(
  tmp_path: Path,
) -> None:
  '''A converted attr whose build fails keeps the conversion hint as its error.

  Once the importer converts the queued attr, the stale pre-fix error is
  misleading: the next session must know that only the build is left.  The
  hint has to survive the failure-time checkout reset like any other refresh.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'demo.json', 'demo')
  original = path.read_text(encoding='utf-8')
  pushed: list[tuple[str, str]] = []

  def fake_retrier(triage_paths: object, attr: str) -> str:
    path.unlink()
    return 'demo'

  def fake_hermes(*args: object, **kwargs: object) -> int:
    return 1

  def reset_queue() -> None:
    path.write_text(original, encoding='utf-8')

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: False,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_ResettingPublisher('packages', pushed, reset_queue),
    )
    == 0
  )
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['error'] == (
    'demo: importer retry converts it to demo, but build validation failed'
  )
  assert saved['attempts'] == 1


def test_import_retry_reclassification_skips_hermes_session(tmp_path: Path) -> None:
  '''The importer can resolve a queued attr without importing a package.

  Fresh importer metadata classifies some attrs as a build hook, an
  unsupported platform, an unfetchable source or a duplicate queue entry.
  Those statuses are terminal: reverting the importer's updated entry would
  spend a Hermes session rediscovering the same classification.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(queue_dir / 'hook.json', 'hook')
  pushed: list[tuple[str, str]] = []
  hermes_calls: list[str] = []

  def fake_retrier(triage_paths: object, attr: str) -> None:
    path.write_text(
      json.dumps(
        {
          'attr': 'hook',
          'error': 'hook: Nix build hook (not a standalone package)',
          'metadata': None,
          'nixpkgs_rev': 'b' * 40,
          'status': 'not-a-package',
        }
      ),
      encoding='utf-8',
    )
    return None

  def fake_hermes(*args: object, **kwargs: object) -> int:
    hermes_calls.append('called')
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  assert hermes_calls == []
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['status'] == 'not-a-package'
  assert ('packages', 'nix-triage: reclassify hook (not-a-package)') in pushed


def test_import_retry_skipped_for_dependency_graph_limit(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  path = _entry(
    queue_dir / 'big.json',
    'big',
    error='big: dependency graph has 1007 packages (limit 128)',
  )
  pushed: list[tuple[str, str]] = []
  retry_calls: list[str] = []
  hermes_calls: list[str] = []

  def fake_retrier(triage_paths: object, attr: str) -> str:
    retry_calls.append(attr)
    return 'big'

  def fake_hermes(*args: object, **kwargs: object) -> int:
    hermes_calls.append('called')
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      import_retrier=fake_retrier,
      publisher_sods=_FakePublisher('sods', pushed),
      publisher_packages=_FakePublisher('packages', pushed),
    )
    == 0
  )
  assert retry_calls == []
  assert hermes_calls == ['called']
  saved = json.loads(path.read_text(encoding='utf-8'))
  assert saved['attempts'] == 1
  assert saved['error'] == 'big: dependency graph has 1007 packages (limit 128)'


def test_import_retry_can_help_only_rejects_graph_limit() -> None:
  tool = _load_tool()
  can_help = tool._import_retry_can_help  # type: ignore[attr-defined]
  assert not can_help({'error': 'demo: dependency graph has 900 packages (limit 128)'})
  assert can_help({'error': 'demo: missing source hash'})
  assert can_help({'error': None})
  assert can_help({})


def test_default_hermes_runner_retries_transient_compression_pause(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.hermes_log.parent.mkdir(parents=True, exist_ok=True)
  calls: list[list[str]] = []
  sleeps: list[float] = []

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(list(command))
    if len(calls) == 1:
      kwargs['stdout'].write(
        'Context compression is temporarily paused after a recent failed '
        'attempt. Please retry in a moment — compression will resume '
        'automatically.\n'
      )
      kwargs['stdout'].flush()
      return subprocess.CompletedProcess(command, 1)
    return subprocess.CompletedProcess(command, 0)

  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  monkeypatch.setattr(tool.time, 'sleep', sleeps.append)  # type: ignore[attr-defined]
  assert tool._default_hermes_runner(paths, 'hermes', 60) == 0  # type: ignore[attr-defined]
  assert len(calls) == 2
  assert sleeps == [tool.HERMES_RETRY_DELAY_SECONDS]  # type: ignore[attr-defined]


def test_default_hermes_runner_gives_up_after_transient_retries(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.hermes_log.parent.mkdir(parents=True, exist_ok=True)
  calls: list[list[str]] = []
  sleeps: list[float] = []

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(list(command))
    kwargs['stdout'].write('Context compression is temporarily paused.\n')
    kwargs['stdout'].flush()
    return subprocess.CompletedProcess(command, 1)

  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  monkeypatch.setattr(tool.time, 'sleep', sleeps.append)  # type: ignore[attr-defined]
  assert tool._default_hermes_runner(paths, 'hermes', 60) == 1  # type: ignore[attr-defined]
  assert len(calls) == tool.HERMES_TRANSIENT_RETRIES  # type: ignore[attr-defined]
  assert sleeps == [tool.HERMES_RETRY_DELAY_SECONDS] * (  # type: ignore[attr-defined]
    tool.HERMES_TRANSIENT_RETRIES - 1  # type: ignore[attr-defined]
  )


def test_default_hermes_runner_does_not_retry_other_failures(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.hermes_log.parent.mkdir(parents=True, exist_ok=True)
  calls: list[list[str]] = []
  sleeps: list[float] = []

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(list(command))
    kwargs['stdout'].write('hermes: model request failed\n')
    kwargs['stdout'].flush()
    return subprocess.CompletedProcess(command, 1)

  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  monkeypatch.setattr(tool.time, 'sleep', sleeps.append)  # type: ignore[attr-defined]
  assert tool._default_hermes_runner(paths, 'hermes', 60) == 1  # type: ignore[attr-defined]
  assert len(calls) == 1
  assert sleeps == []


def test_default_hermes_runner_shares_deadline_across_transient_retries(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''Transient retries must not each receive the full session timeout.

  The systemd unit's TimeoutStartSec covers a single SESSION_TIMEOUT_SECONDS;
  restarting Hermes after a transient abort with a fresh timeout and
  ``--run-budget`` would let the unit kill the session before the outcome is
  recorded.  The retry has to see only the remaining budget.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.hermes_log.parent.mkdir(parents=True, exist_ok=True)
  clock = [0.0]
  calls: list[tuple[float, str, str]] = []
  sleeps: list[float] = []

  def fake_monotonic() -> float:
    return clock[0]

  def fake_sleep(seconds: float) -> None:
    sleeps.append(seconds)
    clock[0] += seconds

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(
      (kwargs['timeout'], command[command.index('--run-budget') + 1], command[0])
    )
    if len(calls) == 1:
      kwargs['stdout'].write('Context compression is temporarily paused.\n')
      kwargs['stdout'].flush()
      clock[0] += 40.0
      return subprocess.CompletedProcess(command, 1)
    return subprocess.CompletedProcess(command, 0)

  monkeypatch.setattr(tool, 'time', types.SimpleNamespace(monotonic=fake_monotonic, sleep=fake_sleep))  # type: ignore[attr-defined]
  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  assert tool._default_hermes_runner(paths, 'hermes', 300) == 0  # type: ignore[attr-defined]
  assert sleeps == [15.0]
  assert [timeout for timeout, _, _ in calls] == [300.0, 245.0]
  # --run-budget reserves 60s for Hermes to wrap up before its subprocess timeout.
  assert [budget for _, budget, _ in calls] == ['240', '185']


def test_default_hermes_runner_returns_timeout_when_deadline_exhausted(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''No further attempt starts once the shared session deadline has passed.'''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.hermes_log.parent.mkdir(parents=True, exist_ok=True)
  clock = [0.0]
  calls: list[list[str]] = []
  sleeps: list[float] = []

  def fake_monotonic() -> float:
    return clock[0]

  def fake_sleep(seconds: float) -> None:
    sleeps.append(seconds)
    clock[0] += seconds

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(list(command))
    kwargs['stdout'].write('Context compression is temporarily paused.\n')
    kwargs['stdout'].flush()
    clock[0] += 29.0
    return subprocess.CompletedProcess(command, 1)

  monkeypatch.setattr(tool, 'time', types.SimpleNamespace(monotonic=fake_monotonic, sleep=fake_sleep))  # type: ignore[attr-defined]
  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  assert tool._default_hermes_runner(paths, 'hermes', 30) == 124  # type: ignore[attr-defined]
  assert len(calls) == 1
  assert sleeps == [1.0]


def test_render_registry_does_not_import_sods(monkeypatch: pytest.MonkeyPatch) -> None:
  tool = _load_tool()
  monkeypatch.setitem(sys.modules, 'nix_import', None)
  monkeypatch.setitem(sys.modules, 'sods_packages', None)
  manifest = {
    'alpha': {'attr': 'alpha', 'module': 'nix_alpha', 'variable': 'nix_alpha'},
  }
  text = tool._render_registry(manifest)  # type: ignore[attr-defined]
  assert 'from sods_packages.imported.nix_alpha import nix_alpha' in text
  assert "('alpha', nix_alpha)," in text


def _git(repo: Path, *arguments: str) -> None:
  completed = subprocess.run(
    ['git', '-C', str(repo), *arguments],
    capture_output=True,
    text=True,
    check=False,
  )
  assert completed.returncode == 0, completed.stderr


def _write_index(repo: Path, tool: object, manifest: dict[str, Any]) -> None:
  manifest_path = repo / tool.GENERATED_MANIFEST  # type: ignore[attr-defined]
  registry_path = repo / tool.GENERATED_REGISTRY  # type: ignore[attr-defined]
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  registry_path.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.write_text(
    json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
  )
  registry_path.write_text(
    tool._render_registry(manifest), encoding='utf-8'  # type: ignore[attr-defined]
  )


def test_publish_rebases_over_concurrent_worker_manifest_updates(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  for key, value in {
    'GIT_AUTHOR_NAME': 'Triage Test',
    'GIT_AUTHOR_EMAIL': 'triage@example.invalid',
    'GIT_COMMITTER_NAME': 'Triage Test',
    'GIT_COMMITTER_EMAIL': 'triage@example.invalid',
  }.items():
    monkeypatch.setenv(key, value)
  remote = tmp_path / 'remote.git'
  remote.mkdir()
  _git(remote, 'init', '--bare', '--initial-branch=main')
  worker = tmp_path / 'worker'
  triage = tmp_path / 'triage'
  _git(tmp_path, 'clone', str(remote), str(worker))
  _git(tmp_path, 'clone', str(remote), str(triage))
  base = {
    'alpha': {'attr': 'alpha', 'module': 'nix_alpha', 'variable': 'nix_alpha'},
    'omega': {'attr': 'omega', 'module': 'nix_omega', 'variable': 'nix_omega'},
  }
  _write_index(worker, tool, base)
  _git(worker, 'add', '-A')
  _git(worker, 'commit', '-m', 'initial')
  _git(worker, 'push', 'origin', 'HEAD:main')
  _git(triage, 'pull', 'origin', 'main')

  worker_manifest = dict(base)
  worker_manifest['middling'] = {
    'attr': 'middling',
    'module': 'nix_middling',
    'variable': 'nix_middling',
  }
  _write_index(worker, tool, worker_manifest)
  _git(worker, 'add', '-A')
  _git(worker, 'commit', '-m', 'nix-import: batch')
  _git(worker, 'push', 'origin', 'HEAD:main')

  triage_manifest = dict(base)
  triage_manifest['middle'] = {
    'attr': 'middle',
    'module': 'nix_middle',
    'variable': 'nix_middle',
  }
  _write_index(triage, tool, triage_manifest)
  (triage / 'src/sods_packages/imported').mkdir(parents=True, exist_ok=True)
  (triage / 'src/sods_packages/imported/nix_middle.py').write_text(
    'nix_middle = None\n', encoding='utf-8'
  )
  publisher = tool.GitPublisher(triage)  # type: ignore[attr-defined]
  resolved: list[bool] = []
  original = publisher._resolve_index_conflicts  # type: ignore[attr-defined]

  def spy() -> bool:
    resolved.append(True)
    return original()

  publisher._resolve_index_conflicts = spy  # type: ignore[method-assign]
  assert publisher.publish('nix-triage: buildable middle') is True
  assert resolved, 'expected a rebase conflict on the generated index files'
  checked = subprocess.run(
    ['git', '-C', str(worker), 'pull', 'origin', 'main'],
    capture_output=True,
    text=True,
    check=False,
  )
  assert checked.returncode == 0, checked.stderr
  published = json.loads(
    (worker / tool.GENERATED_MANIFEST).read_text(encoding='utf-8')  # type: ignore[attr-defined]
  )
  assert set(published) == {'alpha', 'middle', 'middling', 'omega'}
  registry = (worker / tool.GENERATED_REGISTRY).read_text(encoding='utf-8')  # type: ignore[attr-defined]
  assert 'nix_middle' in registry and 'nix_middling' in registry


def test_sync_aborts_rebase_left_by_crashed_publish(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  for key, value in {
    'GIT_AUTHOR_NAME': 'Triage Test',
    'GIT_AUTHOR_EMAIL': 'triage@example.invalid',
    'GIT_COMMITTER_NAME': 'Triage Test',
    'GIT_COMMITTER_EMAIL': 'triage@example.invalid',
  }.items():
    monkeypatch.setenv(key, value)
  remote = tmp_path / 'remote.git'
  remote.mkdir()
  _git(remote, 'init', '--bare', '--initial-branch=main')
  worker = tmp_path / 'worker'
  triage = tmp_path / 'triage'
  _git(tmp_path, 'clone', str(remote), str(worker))
  _git(tmp_path, 'clone', str(remote), str(triage))
  (worker / 'notes.txt').write_text('base\n', encoding='utf-8')
  _git(worker, 'add', '-A')
  _git(worker, 'commit', '-m', 'base')
  _git(worker, 'push', 'origin', 'HEAD:main')
  _git(triage, 'pull', 'origin', 'main')
  (worker / 'notes.txt').write_text('upstream\n', encoding='utf-8')
  _git(worker, 'add', '-A')
  _git(worker, 'commit', '-m', 'upstream change')
  _git(worker, 'push', 'origin', 'HEAD:main')
  (triage / 'notes.txt').write_text('local\n', encoding='utf-8')
  _git(triage, 'add', '-A')
  _git(triage, 'commit', '-m', 'local change')
  conflicted = subprocess.run(
    ['git', '-C', str(triage), 'pull', '--rebase', 'origin', 'main'],
    capture_output=True,
    text=True,
    check=False,
  )
  assert conflicted.returncode != 0
  assert (triage / '.git' / 'rebase-merge').exists()

  tool.GitPublisher(triage).sync()  # type: ignore[attr-defined]

  assert not (triage / '.git' / 'rebase-merge').exists()
  head = subprocess.run(
    ['git', '-C', str(triage), 'rev-parse', 'HEAD'],
    capture_output=True,
    text=True,
    check=True,
  ).stdout.strip()
  upstream = subprocess.run(
    ['git', '-C', str(worker), 'rev-parse', 'HEAD'],
    capture_output=True,
    text=True,
    check=True,
  ).stdout.strip()
  assert head == upstream
  assert (triage / 'notes.txt').read_text(encoding='utf-8') == 'upstream\n'


class _RecordingPublisher:
  def __init__(self, label: str, record: list[tuple[str, str]]) -> None:
    self.label = label
    self.record = record

  def sync(self) -> None:
    return

  def publish(self, message: str) -> bool:
    self.record.append((self.label, message))
    return True


def test_default_store_pruner_keeps_store_when_space_is_plentiful(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.venv.joinpath('bin').mkdir(parents=True)
  paths.venv.joinpath('bin', 'sods').write_text('', encoding='utf-8')
  paths.store.mkdir(parents=True)
  calls: list[object] = []
  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool, '_free_bytes', lambda path: tool.STORE_MIN_FREE_BYTES  # type: ignore[attr-defined]
  )
  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool.subprocess, 'run', lambda *args, **kwargs: calls.append(args)
  )
  assert tool._default_store_pruner(paths) is False  # type: ignore[attr-defined]
  assert calls == []


def test_default_store_pruner_collects_whole_store_when_space_is_low(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  sods = paths.venv / 'bin' / 'sods'
  sods.parent.mkdir(parents=True)
  sods.write_text('', encoding='utf-8')
  paths.store.mkdir(parents=True)
  calls: list[list[str]] = []

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(list(command))
    return subprocess.CompletedProcess(command, 0, '', '')

  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool, '_free_bytes', lambda path: 1024
  )
  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  assert tool._default_store_pruner(paths) is True  # type: ignore[attr-defined]
  assert len(calls) == 1
  command = calls[0]
  assert command[0] == str(sods)
  assert command[1:4] == ['store', '--store-dir', str(paths.store)]
  assert str(paths.db) in command
  assert command[-2:] == ['gc', '--all']


def test_default_store_pruner_reports_failed_collection(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  sods = paths.venv / 'bin' / 'sods'
  sods.parent.mkdir(parents=True)
  sods.write_text('', encoding='utf-8')
  paths.store.mkdir(parents=True)
  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool, '_free_bytes', lambda path: 1024
  )
  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool.subprocess,
    'run',
    lambda command, **kwargs: subprocess.CompletedProcess(command, 1, '', 'denied'),
  )
  assert tool._default_store_pruner(paths) is False  # type: ignore[attr-defined]


def _store_pruner_fixture(tmp_path: Path) -> Any:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  sods = paths.venv / 'bin' / 'sods'
  sods.parent.mkdir(parents=True)
  sods.write_text('', encoding='utf-8')
  paths.store.mkdir(parents=True)
  return tool, paths


def test_default_store_pruner_skips_until_store_has_regrown(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool, paths = _store_pruner_fixture(tmp_path)
  free = 18 * 1024**3
  calls: list[list[str]] = []

  def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    calls.append(list(command))
    return subprocess.CompletedProcess(command, 0, '', '')

  monkeypatch.setattr(tool, '_free_bytes', lambda path: free)  # type: ignore[attr-defined]
  monkeypatch.setattr(tool.subprocess, 'run', fake_run)  # type: ignore[attr-defined]
  assert tool._default_store_pruner(paths) is True  # type: ignore[attr-defined]
  assert len(calls) == 1
  state = json.loads(
    paths.store_gc_state_file.read_text(encoding='utf-8')  # type: ignore[attr-defined]
  )
  assert state == {'free_after': free}
  # A later session with the same free space must reuse the warm cache.
  assert tool._default_store_pruner(paths) is False  # type: ignore[attr-defined]
  assert len(calls) == 1
  # Space consumed by other workloads within the step still skips.
  free = 18 * 1024**3 - (tool.STORE_GC_RETRIGGER_BYTES - 1)  # type: ignore[attr-defined]
  assert tool._default_store_pruner(paths) is False  # type: ignore[attr-defined]
  assert len(calls) == 1
  # Once another full step was consumed, collect again.
  free = 18 * 1024**3 - tool.STORE_GC_RETRIGGER_BYTES  # type: ignore[attr-defined]
  assert tool._default_store_pruner(paths) is True  # type: ignore[attr-defined]
  assert len(calls) == 2


def test_default_store_pruner_failed_collection_keeps_baseline(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool, paths = _store_pruner_fixture(tmp_path)
  paths.store_gc_state_file.parent.mkdir(parents=True)  # type: ignore[attr-defined]
  paths.store_gc_state_file.write_text(  # type: ignore[attr-defined]
    json.dumps({'free_after': 18 * 1024**3}), encoding='utf-8'
  )
  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool, '_free_bytes', lambda path: 16 * 1024**3
  )
  monkeypatch.setattr(  # type: ignore[attr-defined]
    tool.subprocess,
    'run',
    lambda command, **kwargs: subprocess.CompletedProcess(command, 1, '', 'denied'),
  )
  assert tool._default_store_pruner(paths) is False  # type: ignore[attr-defined]
  state = json.loads(
    paths.store_gc_state_file.read_text(encoding='utf-8')  # type: ignore[attr-defined]
  )
  assert state == {'free_after': 18 * 1024**3}


def test_free_bytes_walks_up_to_existing_parent(tmp_path: Path) -> None:
  tool = _load_tool()
  assert tool._free_bytes(tmp_path / 'missing' / 'store') > 0  # type: ignore[attr-defined]


def test_run_one_prunes_store_before_starting_session(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  order: list[str] = []

  def fake_pruner(triage_paths: object) -> bool:
    order.append('prune')
    return True

  def fake_hermes(*args: object, **kwargs: object) -> int:
    order.append('hermes')
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 0

  pushed: list[tuple[str, str]] = []
  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      store_pruner=fake_pruner,
      publisher_sods=_RecordingPublisher('sods', pushed),
      publisher_packages=_RecordingPublisher('packages', pushed),
    )
    == 0
  )
  assert order == ['prune', 'hermes']


def _workspace(root: Path, name: str, *, age_seconds: float) -> Path:
  path = root / name
  (path / 'source').mkdir(parents=True)
  (path / 'tmp').mkdir()
  (path / 'source' / 'archive.tar.gz').write_text('payload', encoding='utf-8')
  timestamp = 1_000_000_000.0 - age_seconds
  for item in (path, path / 'source', path / 'tmp', path / 'source' / 'archive.tar.gz'):
    os.utime(item, (timestamp, timestamp))
  return path


def test_remove_stale_build_dirs_keeps_active_workspaces(tmp_path: Path) -> None:
  tool = _load_tool()
  stale = _workspace(tmp_path, 'sods-build-stale', age_seconds=3 * 3600)
  fresh = _workspace(tmp_path, 'sods-build-fresh', age_seconds=60)
  removed = tool._remove_stale_build_dirs(  # type: ignore[attr-defined]
    tmp_path, now=1_000_000_000.0
  )
  assert removed == ['sods-build-stale']
  assert not stale.exists()
  assert (fresh / 'source' / 'archive.tar.gz').is_file()


def test_remove_stale_build_dirs_uses_recent_child_activity(tmp_path: Path) -> None:
  '''A build that unpacked sources recently is still active, not stale.'''
  tool = _load_tool()
  workspace = _workspace(tmp_path, 'sods-build-active', age_seconds=3 * 3600)
  os.utime(workspace / 'source', (1_000_000_000.0, 1_000_000_000.0))
  removed = tool._remove_stale_build_dirs(  # type: ignore[attr-defined]
    tmp_path, now=1_000_000_000.0
  )
  assert removed == []
  assert workspace.is_dir()


def test_remove_stale_build_dirs_ignores_other_entries(tmp_path: Path) -> None:
  tool = _load_tool()
  other = tmp_path / 'pytest-of-j'
  other.mkdir()
  os.utime(other, (1_000_000_000.0 - 86400, 1_000_000_000.0 - 86400))
  file_entry = tmp_path / 'sods-build-file'
  file_entry.write_text('not a workspace', encoding='utf-8')
  os.utime(file_entry, (1_000_000_000.0 - 86400, 1_000_000_000.0 - 86400))
  link = tmp_path / 'sods-build-link'
  link.symlink_to(other)
  os.utime(link, (1_000_000_000.0 - 86400, 1_000_000_000.0 - 86400))
  assert (
    tool._remove_stale_build_dirs(  # type: ignore[attr-defined]
      tmp_path, now=1_000_000_000.0
    )
    == []
  )
  assert other.is_dir()
  assert file_entry.is_file()
  assert link.is_symlink()


def test_remove_stale_build_dirs_removes_stale_origin_trees(tmp_path: Path) -> None:
  '''A killed build leaks the unpacked download origin next to its workspace.'''
  tool = _load_tool()
  stale = _workspace(tmp_path, 'sods-origin-stale', age_seconds=3 * 3600)
  fresh = _workspace(tmp_path, 'sods-origin-fresh', age_seconds=60)
  removed = tool._remove_stale_build_dirs(  # type: ignore[attr-defined]
    tmp_path, now=1_000_000_000.0
  )
  assert removed == ['sods-origin-stale']
  assert not stale.exists()
  assert (fresh / 'source' / 'archive.tar.gz').is_file()


def test_remove_stale_build_dirs_removes_stale_pytest_garbage(tmp_path: Path) -> None:
  '''A killed pytest run leaves ``garbage-*`` bases it never collects.'''
  tool = _load_tool()
  pytest_root = tmp_path / 'pytest-of-j'
  garbage = _workspace(pytest_root, 'garbage-old', age_seconds=3 * 3600)
  fresh_garbage = _workspace(pytest_root, 'garbage-new', age_seconds=60)
  live = _workspace(pytest_root, 'pytest-7', age_seconds=3 * 3600)
  removed = tool._remove_stale_build_dirs(  # type: ignore[attr-defined]
    tmp_path, now=1_000_000_000.0
  )
  assert removed == ['pytest-of-j/garbage-old']
  assert not garbage.exists()
  assert (fresh_garbage / 'source').is_dir()
  assert (live / 'source' / 'archive.tar.gz').is_file()


def test_remove_stale_build_dirs_removes_read_only_trees(tmp_path: Path) -> None:
  '''Unpacked dependency caches keep directories read-only.'''
  tool = _load_tool()
  workspace = _workspace(tmp_path, 'sods-build-vendor', age_seconds=3 * 3600)
  readonly = workspace / 'source' / 'cache'
  readonly.mkdir()
  (readonly / 'module.go').write_text('package module', encoding='utf-8')
  old = 1_000_000_000.0 - 3 * 3600
  for item in (workspace / 'source', readonly):
    os.utime(item, (old, old))
  readonly.chmod(0o500)
  try:
    removed = tool._remove_stale_build_dirs(  # type: ignore[attr-defined]
      tmp_path, now=1_000_000_000.0
    )
  finally:
    if readonly.exists():
      readonly.chmod(0o700)
  assert removed == ['sods-build-vendor']
  assert not workspace.exists()


def test_remove_stale_build_dirs_handles_missing_root(tmp_path: Path) -> None:
  tool = _load_tool()
  assert (
    tool._remove_stale_build_dirs(tmp_path / 'missing')  # type: ignore[attr-defined]
    == []
  )


def test_remove_stale_output_staging_removes_stale_trees(tmp_path: Path) -> None:
  '''A build killed mid-flight leaves its output staging tree in the store.'''
  tool = _load_tool()
  store = tmp_path / 'store'
  store.mkdir()
  stale = _workspace(store, '.sods-output-stale', age_seconds=3 * 3600)
  fresh = _workspace(store, '.sods-output-fresh', age_seconds=60)
  registered = _workspace(store, 'abc123-source', age_seconds=3 * 3600)
  removed = tool._remove_stale_output_staging(  # type: ignore[attr-defined]
    store, now=1_000_000_000.0
  )
  assert removed == ['.sods-output-stale']
  assert not stale.exists()
  assert (fresh / 'source' / 'archive.tar.gz').is_file()
  assert (registered / 'source' / 'archive.tar.gz').is_file()


def test_remove_stale_output_staging_ignores_live_builds(tmp_path: Path) -> None:
  '''A build still writing into its staging tree is not stale.'''
  tool = _load_tool()
  store = tmp_path / 'store'
  store.mkdir()
  workspace = _workspace(store, '.sods-output-active', age_seconds=3 * 3600)
  os.utime(workspace / 'source', (1_000_000_000.0, 1_000_000_000.0))
  assert (
    tool._remove_stale_output_staging(store, now=1_000_000_000.0)  # type: ignore[attr-defined]
    == []
  )
  assert workspace.is_dir()


def test_remove_stale_output_staging_handles_missing_root(tmp_path: Path) -> None:
  tool = _load_tool()
  assert (
    tool._remove_stale_output_staging(tmp_path / 'missing')  # type: ignore[attr-defined]
    == []
  )


def test_prune_stale_preserved_changes_drops_unqueued_attrs(tmp_path: Path) -> None:
  '''A preserved patch for an attr no longer queued is dead state.'''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.queue_dir.mkdir(parents=True)
  _entry(paths.queue_dir / 'demo.json', 'demo')
  live = paths.preserved_dir / 'demo'
  live.mkdir(parents=True)
  (live / 'sods.patch').write_text('diff\n', encoding='utf-8')
  stale = paths.preserved_dir / 'gone'
  stale.mkdir()
  (stale / 'sods.patch').write_text('diff\n', encoding='utf-8')
  removed = tool._prune_stale_preserved_changes(paths)  # type: ignore[attr-defined]
  assert removed == ['gone']
  assert not stale.exists()
  assert (live / 'sods.patch').is_file()


def test_prune_stale_preserved_changes_drops_retired_entries(tmp_path: Path) -> None:
  '''A retired queue entry (any terminal status) is dead preserved state.

  Reclassified entries stay in the queue directory with a terminal status, so
  only ``needs-triage`` entries can still be selected for another attempt.
  '''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  paths.queue_dir.mkdir(parents=True)
  _entry(paths.queue_dir / 'retired.json', 'retired', status='unsupported-platform')
  retired = paths.preserved_dir / 'retired'
  retired.mkdir(parents=True)
  (retired / 'sods.patch').write_text('diff\n', encoding='utf-8')
  _entry(paths.queue_dir / 'human.json', 'human', status='needs-human')
  human = paths.preserved_dir / 'human'
  human.mkdir(parents=True)
  (human / 'sods.patch').write_text('diff\n', encoding='utf-8')
  removed = tool._prune_stale_preserved_changes(paths)  # type: ignore[attr-defined]
  assert removed == ['human', 'retired']
  assert not retired.exists()
  assert not human.exists()


def test_prune_stale_preserved_changes_handles_missing_dir(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  assert tool._prune_stale_preserved_changes(paths) == []  # type: ignore[attr-defined]


def test_run_one_prunes_stale_preserved_changes(tmp_path: Path) -> None:
  '''The run drops preserved changes of attrs that left the queue.'''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  live = paths.preserved_dir / 'demo'
  live.mkdir(parents=True)
  (live / 'sods.patch').write_text('diff\n', encoding='utf-8')
  stale = paths.preserved_dir / 'gone'
  stale.mkdir()
  (stale / 'sods.patch').write_text('diff\n', encoding='utf-8')
  seen: list[bool] = []

  def fake_hermes(*args: object, **kwargs: object) -> int:
    seen.append(stale.exists())
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 0

  pushed: list[tuple[str, str]] = []
  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      store_pruner=lambda triage_paths: False,
      build_dir_cleaner=lambda: [],
      publisher_sods=_RecordingPublisher('sods', pushed),
      publisher_packages=_RecordingPublisher('packages', pushed),
    )
    == 0
  )
  assert seen == [False]
  assert not stale.exists()


def test_run_one_cleans_build_dirs_before_pruning_store(tmp_path: Path) -> None:
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  order: list[str] = []

  def fake_cleaner() -> list[str]:
    order.append('clean')
    return ['sods-build-abandoned']

  def fake_pruner(triage_paths: object) -> bool:
    order.append('prune')
    return True

  def fake_hermes(*args: object, **kwargs: object) -> int:
    order.append('hermes')
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 0

  pushed: list[tuple[str, str]] = []
  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      store_pruner=fake_pruner,
      build_dir_cleaner=fake_cleaner,
      publisher_sods=_RecordingPublisher('sods', pushed),
      publisher_packages=_RecordingPublisher('packages', pushed),
    )
    == 0
  )
  assert order == ['clean', 'prune', 'hermes']


def test_run_one_cleans_stale_store_staging_before_pruning(tmp_path: Path) -> None:
  '''Killed builds leave output staging trees that must go before collection.'''
  tool = _load_tool()
  paths = tool.TriagePaths.for_root(tmp_path)  # type: ignore[attr-defined]
  queue_dir = paths.packages_repo / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  paths.store.mkdir(parents=True)
  staging = _workspace(paths.store, '.sods-output-abandoned', age_seconds=3 * 3600)
  seen: list[bool] = []

  def fake_pruner(triage_paths: object) -> bool:
    seen.append(staging.exists())
    return False

  def fake_hermes(*args: object, **kwargs: object) -> int:
    paths.outcome_file.write_text(
      json.dumps({'status': 'built', 'package': 'demo', 'summary': 'ok'}),
      encoding='utf-8',
    )
    return 0

  pushed: list[tuple[str, str]] = []
  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=fake_hermes,
      validator=lambda package: True,
      test_validator=lambda: True,
      store_pruner=fake_pruner,
      build_dir_cleaner=lambda: [],
      publisher_sods=_RecordingPublisher('sods', pushed),
      publisher_packages=_RecordingPublisher('packages', pushed),
    )
    == 0
  )
  assert seen == [False]
  assert not staging.exists()


def _git_env(monkeypatch: pytest.MonkeyPatch) -> None:
  for key, value in {
    'GIT_AUTHOR_NAME': 'Triage Test',
    'GIT_AUTHOR_EMAIL': 'triage@example.invalid',
    'GIT_COMMITTER_NAME': 'Triage Test',
    'GIT_COMMITTER_EMAIL': 'triage@example.invalid',
  }.items():
    monkeypatch.setenv(key, value)


def _remote_clone(tmp_path: Path, name: str) -> tuple[Path, Path, Path]:
  '''Create a bare remote, a worker clone and a triage clone of ``name``.'''
  remote = tmp_path / f'{name}-remote.git'
  remote.mkdir()
  _git(remote, 'init', '--bare', '--initial-branch=main')
  worker = tmp_path / f'{name}-worker'
  triage = tmp_path / f'{name}-triage'
  _git(tmp_path, 'clone', str(remote), str(worker))
  _git(tmp_path, 'clone', str(remote), str(triage))
  return remote, worker, triage


def _commit_and_push(repo: Path, message: str) -> None:
  _git(repo, 'add', '-A')
  _git(repo, 'commit', '-m', message)
  _git(repo, 'push', 'origin', 'HEAD:main')


def test_preserve_uncommitted_round_trips_after_sync(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''A preserved patch restores tracked edits and new files after a reset.'''
  tool = _load_tool()
  _git_env(monkeypatch)
  _, worker, triage = _remote_clone(tmp_path, 'sods')
  (worker / 'notes.txt').write_text('base\n', encoding='utf-8')
  (worker / 'imports' / 'queue' / 'nix').mkdir(parents=True)
  (worker / 'imports' / 'queue' / 'nix' / 'demo.json').write_text(
    '{}\n', encoding='utf-8'
  )
  _commit_and_push(worker, 'base')
  _git(triage, 'pull', 'origin', 'main')

  (triage / 'notes.txt').write_text('session fix\n', encoding='utf-8')
  (triage / 'src').mkdir()
  (triage / 'src' / 'new_fix.py').write_text('new = True\n', encoding='utf-8')
  (triage / 'imports' / 'queue' / 'nix' / 'demo.json').write_text(
    '{"attempts": 1}\n', encoding='utf-8'
  )
  publisher = tool.GitPublisher(triage)  # type: ignore[attr-defined]
  patch = publisher.preserve_uncommitted(tmp_path / 'preserved' / 'sods.patch')

  assert patch is not None and patch.is_file()
  text = patch.read_text(encoding='utf-8')
  assert 'new_fix.py' in text
  assert 'imports/queue' not in text

  publisher.sync()
  assert (triage / 'notes.txt').read_text(encoding='utf-8') == 'base\n'
  assert not (triage / 'src' / 'new_fix.py').exists()
  assert (triage / 'imports' / 'queue' / 'nix' / 'demo.json').read_text(
    encoding='utf-8'
  ) == '{}\n'

  assert publisher.apply_preserved(patch) is True
  assert (triage / 'notes.txt').read_text(encoding='utf-8') == 'session fix\n'
  assert (triage / 'src' / 'new_fix.py').read_text(encoding='utf-8') == 'new = True\n'
  assert (triage / 'imports' / 'queue' / 'nix' / 'demo.json').read_text(
    encoding='utf-8'
  ) == '{}\n'


def test_preserve_uncommitted_returns_none_for_clean_checkout(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  tool = _load_tool()
  _git_env(monkeypatch)
  _, worker, triage = _remote_clone(tmp_path, 'sods')
  (worker / 'notes.txt').write_text('base\n', encoding='utf-8')
  _commit_and_push(worker, 'base')
  _git(triage, 'pull', 'origin', 'main')

  publisher = tool.GitPublisher(triage)  # type: ignore[attr-defined]
  assert publisher.preserve_uncommitted(tmp_path / 'clean.patch') is None
  assert not (tmp_path / 'clean.patch').exists()


def test_apply_preserved_skips_conflicting_generated_file(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  '''One stale bookkeeping hunk must not discard the rest of the patch.'''
  tool = _load_tool()
  _git_env(monkeypatch)
  _, worker, triage = _remote_clone(tmp_path, 'packages')
  for name in ('a_notes.txt', 'm_manifest.json', 'z_tail.txt'):
    (worker / name).write_text('base\n', encoding='utf-8')
  _commit_and_push(worker, 'base')
  _git(triage, 'pull', 'origin', 'main')

  (triage / 'a_notes.txt').write_text('session fix\n', encoding='utf-8')
  (triage / 'm_manifest.json').write_text('session manifest\n', encoding='utf-8')
  (triage / 'z_tail.txt').write_text('session tail\n', encoding='utf-8')
  (triage / 'new_module.py').write_text('new = True\n', encoding='utf-8')
  publisher = tool.GitPublisher(triage)  # type: ignore[attr-defined]
  patch = publisher.preserve_uncommitted(tmp_path / 'preserved' / 'packages.patch')
  assert patch is not None

  # The generated manifest moves on upstream while the patch waits for the
  # next attempt, so the patch no longer applies as a whole.
  (worker / 'm_manifest.json').write_text('upstream manifest\n', encoding='utf-8')
  _commit_and_push(worker, 'batch')
  publisher.sync()
  assert (triage / 'm_manifest.json').read_text(
    encoding='utf-8'
  ) == 'upstream manifest\n'

  assert publisher.apply_preserved(patch) is True
  assert (triage / 'a_notes.txt').read_text(encoding='utf-8') == 'session fix\n'
  assert (triage / 'z_tail.txt').read_text(encoding='utf-8') == 'session tail\n'
  assert (triage / 'new_module.py').read_text(encoding='utf-8') == 'new = True\n'
  assert (triage / 'm_manifest.json').read_text(
    encoding='utf-8'
  ) == 'upstream manifest\n'
  output = capsys.readouterr().out
  assert 'restored 3 of 4 files' in output
  assert 'skipped m_manifest.json' in output


def test_failed_attempt_preserves_and_restores_changes(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''Fixes from a failed session survive the reset and reach the next attempt.'''
  tool = _load_tool()
  _git_env(monkeypatch)
  _, sods_worker, sods_triage = _remote_clone(tmp_path, 'sods')
  (sods_worker / 'notes.txt').write_text('base\n', encoding='utf-8')
  _commit_and_push(sods_worker, 'base')
  _git(sods_triage, 'pull', 'origin', 'main')
  _, packages_worker, packages_triage = _remote_clone(tmp_path, 'packages')
  queue_dir = packages_worker / 'imports' / 'queue' / 'nix'
  queue_dir.mkdir(parents=True)
  _entry(queue_dir / 'demo.json', 'demo')
  _commit_and_push(packages_worker, 'queue')
  _git(packages_triage, 'pull', 'origin', 'main')

  root = tmp_path / 'triage-root'
  paths = tool.TriagePaths.for_root(root)  # type: ignore[attr-defined]
  (paths.sods_repo.parent).mkdir(parents=True, exist_ok=True)
  sods_triage.rename(paths.sods_repo)
  packages_triage.rename(paths.packages_repo)

  def failing_session(*args: object, **kwargs: object) -> int:
    (paths.sods_repo / 'notes.txt').write_text('session fix\n', encoding='utf-8')
    (paths.sods_repo / 'importer_fix.py').write_text('fix = True\n', encoding='utf-8')
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=failing_session,
      validator=lambda package: True,
      test_validator=lambda: True,
      store_pruner=lambda triage_paths: False,
      build_dir_cleaner=lambda: [],
      publisher_sods=tool.GitPublisher(paths.sods_repo),  # type: ignore[attr-defined]
      publisher_packages=tool.GitPublisher(paths.packages_repo),  # type: ignore[attr-defined]
    )
    == 0
  )
  patch = paths.preserved_dir / 'demo' / 'sods.patch'
  assert patch.is_file()
  assert 'importer_fix.py' in patch.read_text(encoding='utf-8')
  assert (paths.sods_repo / 'notes.txt').read_text(encoding='utf-8') == 'base\n'
  assert not (paths.sods_repo / 'importer_fix.py').exists()

  seen: list[bool] = []
  prompts: list[str] = []

  def observing_session(*args: object, **kwargs: object) -> int:
    seen.append((paths.sods_repo / 'importer_fix.py').exists())
    prompts.append(paths.prompt_file.read_text(encoding='utf-8'))
    return 1

  assert (
    tool.run_one(  # type: ignore[attr-defined]
      paths,
      max_attempts=3,
      template='attr={{ATTR}}',
      hermes_runner=observing_session,
      validator=lambda package: True,
      test_validator=lambda: True,
      store_pruner=lambda triage_paths: False,
      build_dir_cleaner=lambda: [],
      publisher_sods=tool.GitPublisher(paths.sods_repo),  # type: ignore[attr-defined]
      publisher_packages=tool.GitPublisher(paths.packages_repo),  # type: ignore[attr-defined]
    )
    == 0
  )
  assert seen == [True]
  assert 'Changes preserved from the previous failed attempt' in prompts[0]
  saved = json.loads((paths.queue_dir / 'demo.json').read_text(encoding='utf-8'))
  assert saved['attempts'] == 2
  assert saved['status'] == 'needs-triage'
