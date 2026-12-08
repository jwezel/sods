'''Strings that remember which store paths they mention.

Python strings cannot carry provenance, and f-strings cannot preserve it even
if a ``str`` subclass tries: CPython's ``BUILD_STRING`` returns an exact
``str``.  SODS therefore uses an explicit ``Text`` value whose context is a set
of store paths, and whose ``__format__`` refuses to run.  Use ``/``, ``+``, or
``Text.fmt`` instead.
'''

from __future__ import annotations

import string
from dataclasses import dataclass, field

from sods.core.errors import ContextLostError
from sods.core.storepath import StorePath


def as_text(value: object) -> Text:
  '''Convert a value that is safe to embed in a build command.'''
  if isinstance(value, Text):
    return value
  if isinstance(value, StorePath):
    return Text(str(value), frozenset({value}))
  if isinstance(value, str):
    return Text(value)
  if isinstance(value, int) and not isinstance(value, bool):
    return Text(str(value))
  raise TypeError(f'cannot use {type(value).__name__} as build text')


def _join_paths(left: str, right: str) -> str:
  if not left:
    return right
  if not right:
    return left
  if right.startswith('/'):
    return right
  return left.rstrip('/') + '/' + right


@dataclass(frozen=True, slots=True)
class Text:
  '''An immutable string fragment plus the store paths it references.'''

  value: str = ''
  context: frozenset[StorePath] = field(default=frozenset())

  def __post_init__(self) -> None:
    object.__setattr__(self, 'context', frozenset(self.context))

  def __str__(self) -> str:
    return self.value

  def __format__(self, format_spec: str) -> str:
    raise ContextLostError(
      'formatting a Text value drops its store-path context; '
      "use Text.fmt(), Text / 'path', or Text + 'suffix'"
    )

  def __add__(self, other: TextValue) -> Text:
    right = as_text(other)
    return Text(self.value + right.value, self.context | right.context)

  def __radd__(self, other: TextValue) -> Text:
    return as_text(other) + self

  def __truediv__(self, other: TextValue) -> Text:
    right = as_text(other)
    return Text(_join_paths(self.value, right.value), self.context | right.context)

  def fmt(self, template: str, **values: TextValue) -> Text:
    '''Interpolate ``{name}`` placeholders while accumulating their context.

    ``template`` is the complete result; the receiver's value is not prefixed.
    The receiver contributes only its context.  Use ``receiver / template``
    when a prefix is wanted.
    '''
    formatter = _ContextFormatter()
    rendered = formatter.vformat(template, (), values)
    return Text(rendered, self.context | formatter.context)

  @property
  def references(self) -> frozenset[StorePath]:
    '''Return the store paths this text depends on.'''
    return self.context


class _ContextFormatter(string.Formatter):
  '''A formatter that records references instead of discarding them.'''

  def __init__(self) -> None:
    super().__init__()
    self.context: set[StorePath] = set()

  def format_field(self, value: object, format_spec: str) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
      return format(value, format_spec)
    text = as_text(value)
    self.context.update(text.context)
    return format(text.value, format_spec) if format_spec else text.value

  def convert_field(self, value: object, conversion: str | None) -> object:
    if conversion is None:
      return value
    raise ContextLostError('conversions are not allowed in Text.fmt()')


TextValue = str | int | StorePath | Text
