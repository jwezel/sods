'''Memoised thunks, the basis for recursive package scopes.'''

from __future__ import annotations

from collections.abc import Callable
from typing import Generic, TypeVar, cast

from sods.core.errors import CycleError

T = TypeVar('T')
U = TypeVar('U')

_UNSET = object()


class Lazy(Generic[T]):
  '''A value computed at most once, with self-reference detection.'''

  __slots__ = ('_thunk', '_value', '_evaluating')

  def __init__(self, thunk: Callable[[], T]) -> None:
    self._thunk: Callable[[], T] | None = thunk
    self._value: object = _UNSET
    self._evaluating = False

  @classmethod
  def of(cls, value: T) -> Lazy[T]:
    '''Wrap an already-computed value.'''
    lazy = cls(lambda: value)
    lazy._value = value
    lazy._thunk = None
    return lazy

  def force(self) -> T:
    '''Compute and memoise the value.'''
    if self._value is not _UNSET:
      return cast(T, self._value)
    if self._evaluating:
      raise CycleError('lazy value depends on itself')
    if self._thunk is None:
      raise CycleError('lazy value has no thunk')
    self._evaluating = True
    try:
      value = self._thunk()
    finally:
      self._evaluating = False
    self._value = value
    self._thunk = None
    return value

  def map(self, function: Callable[[T], U]) -> Lazy[U]:
    '''Return a lazily transformed value.'''
    return Lazy(lambda: function(self.force()))

  @property
  def forced(self) -> bool:
    '''Return whether the value has already been computed.'''
    return self._value is not _UNSET

  def __repr__(self) -> str:
    if self._value is _UNSET:
      return 'Lazy(<unforced>)'
    return f'Lazy({self._value!r})'
