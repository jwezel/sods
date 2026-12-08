'''Build steps and immutable phase lists.'''

from __future__ import annotations

from collections.abc import Iterable
from typing import TypeAlias

from sods.core.storepath import StorePath, valid_name
from sods.core.text import Text
from sods.core.values import record
from sods.pkgs.errors import PhaseError


@record
class Shell:
  '''Run a shell script fragment.'''

  script: Text

  def references(self) -> frozenset[StorePath]:
    '''Return the store paths this step mentions.'''
    return self.script.context


@record
class Run:
  '''Run a program with an argument vector (no shell).'''

  program: Text
  args: tuple[Text, ...] = ()

  def references(self) -> frozenset[StorePath]:
    '''Return the store paths this step mentions.'''
    found = set(self.program.context)
    for argument in self.args:
      found.update(argument.context)
    return frozenset(found)


@record
class Copy:
  '''Copy a file or directory.'''

  source: Text
  destination: Text
  recursive: bool = True

  def references(self) -> frozenset[StorePath]:
    '''Return the store paths this step mentions.'''
    return self.source.context | self.destination.context


Step: TypeAlias = Shell | Run | Copy


@record
class Phase:
  '''A named, ordered list of steps.'''

  name: str
  steps: tuple[Step, ...] = ()

  def __post_init__(self) -> None:
    if not valid_name(self.name):
      raise PhaseError(f'invalid phase name: {self.name!r}')

  def references(self) -> frozenset[StorePath]:
    '''Return every store path mentioned by this phase.'''
    found: set[StorePath] = set()
    for step in self.steps:
      found.update(step.references())
    return frozenset(found)


@record
class Phases:
  '''An immutable sequence of uniquely named phases.'''

  items: tuple[Phase, ...] = ()

  def __post_init__(self) -> None:
    names = [phase.name for phase in self.items]
    if len(set(names)) != len(names):
      raise PhaseError('duplicate phase names')

  @classmethod
  def of(cls, *phases: Phase) -> Phases:
    '''Build a phase list.'''
    return cls(tuple(phases))

  def names(self) -> tuple[str, ...]:
    '''Return phase names in order.'''
    return tuple(phase.name for phase in self.items)

  def get(self, name: str) -> Phase:
    '''Return the phase called ``name``.'''
    for phase in self.items:
      if phase.name == name:
        return phase
    raise PhaseError(f'unknown phase: {name}')

  def replace(self, name: str, steps: Iterable[Step]) -> Phases:
    '''Replace the steps of an existing phase.'''
    replacement = Phase(name, tuple(steps))
    found = False
    items: list[Phase] = []
    for phase in self.items:
      if phase.name == name:
        items.append(replacement)
        found = True
      else:
        items.append(phase)
    if not found:
      raise PhaseError(f'unknown phase: {name}')
    return Phases(tuple(items))

  def before(self, anchor: str, phase: Phase) -> Phases:
    '''Insert ``phase`` before ``anchor``.'''
    items: list[Phase] = []
    found = False
    for existing in self.items:
      if existing.name == anchor:
        items.append(phase)
        found = True
      items.append(existing)
    if not found:
      raise PhaseError(f'unknown phase: {anchor}')
    return Phases(tuple(items))

  def after(self, anchor: str, phase: Phase) -> Phases:
    '''Insert ``phase`` after ``anchor``.'''
    items: list[Phase] = []
    found = False
    for existing in self.items:
      items.append(existing)
      if existing.name == anchor:
        items.append(phase)
        found = True
    if not found:
      raise PhaseError(f'unknown phase: {anchor}')
    return Phases(tuple(items))

  def delete(self, name: str) -> Phases:
    '''Remove a phase.'''
    items = tuple(phase for phase in self.items if phase.name != name)
    if len(items) == len(self.items):
      raise PhaseError(f'unknown phase: {name}')
    return Phases(items)

  def skip(self, name: str) -> Phases:
    '''Keep a phase but remove all of its steps.'''
    return self.replace(name, ())

  def references(self) -> frozenset[StorePath]:
    '''Return every store path mentioned by these phases.'''
    found: set[StorePath] = set()
    for phase in self.items:
      found.update(phase.references())
    return frozenset(found)
