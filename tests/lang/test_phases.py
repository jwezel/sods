from __future__ import annotations

import pytest

from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.pkgs.errors import PhaseError
from sods.pkgs.phases import Copy, Phase, Phases, Run, Shell

DEPENDENCY = StorePath('0' * 32, 'dependency')


def test_phase_order_and_names() -> None:
  phases = Phases.of(
    Phase('unpack', (Shell(Text('unpack')),)),
    Phase('build', (Shell(Text('build')),)),
    Phase('install', (Shell(Text('install')),)),
  )
  assert phases.names() == ('unpack', 'build', 'install')


def test_replace_and_skip_keep_the_name() -> None:
  phases = Phases.of(Phase('configure', (Shell(Text('old')),)), Phase('build'))
  replaced = phases.replace('configure', (Shell(Text('new')),))
  step = replaced.get('configure').steps[0]
  assert isinstance(step, Shell)
  assert step.script.value == 'new'
  skipped = phases.skip('configure')
  assert skipped.names() == phases.names()
  assert skipped.get('configure').steps == ()


def test_before_and_after() -> None:
  phases = Phases.of(Phase('build'), Phase('install'))
  before = phases.before('build', Phase('configure'))
  assert before.names() == ('configure', 'build', 'install')
  after = phases.after('build', Phase('check'))
  assert after.names() == ('build', 'check', 'install')


def test_delete() -> None:
  phases = Phases.of(Phase('build'), Phase('install'))
  assert phases.delete('build').names() == ('install',)
  with pytest.raises(PhaseError):
    phases.delete('missing')


def test_unknown_phase_operations_fail() -> None:
  phases = Phases.of(Phase('build'))
  with pytest.raises(PhaseError):
    phases.get('missing')
  with pytest.raises(PhaseError):
    phases.replace('missing', ())
  with pytest.raises(PhaseError):
    phases.before('missing', Phase('x'))
  with pytest.raises(PhaseError):
    phases.after('missing', Phase('x'))


def test_duplicate_phase_names_fail() -> None:
  with pytest.raises(PhaseError):
    Phases.of(Phase('build'), Phase('build'))


def test_step_references_are_collected() -> None:
  text = Text('uses dependency', frozenset({DEPENDENCY}))
  phases = Phases.of(
    Phase(
      'install',
      (
        Shell(text),
        Run(Text('/bin/true'), (Text('--flag', frozenset({DEPENDENCY})),)),
        Copy(Text('source', frozenset({DEPENDENCY})), Text('/dest')),
      ),
    )
  )
  assert phases.references() == frozenset({DEPENDENCY})
