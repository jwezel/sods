'''Immutable value building blocks.

SODS records are frozen dataclasses; maps are sorted and immutable.  Value
semantics is not a convention here but the representation: there is no place to
put mutable state.
'''

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Generic, TypeVar, dataclass_transform

from sods.core.hashing import Hash
from sods.core.storepath import StorePath

T = TypeVar('T')
K = TypeVar('K')
V = TypeVar('V')


@dataclass_transform(frozen_default=True)
def record(cls: type[T]) -> type[T]:
  '''Turn a class into a frozen, slotted value with structural equality.

  >>> @record
  ... class Point:
  ...     x: int
  ...     y: int
  >>> Point(1, 2) == Point(1, 2)
  True
  '''
  from dataclasses import dataclass

  return dataclass(frozen=True, slots=True)(cls)


_KEY_TYPES = (str, int, bytes, Hash, StorePath)


def _sort_key(key: object) -> tuple[str, str]:
  '''Order map keys deterministically, independent of hash randomisation.

  The supported key types all have a unique ``str`` representation within
  their own type. ``Text`` is deliberately excluded: its ``str`` is only the
  value, so two texts with the same value but different context would tie.
  '''
  if not isinstance(key, _KEY_TYPES):
    raise TypeError(
      'Map keys must be str, int, bytes, StorePath, or Hash; '
      f'got {type(key).__name__}'
    )
  return (type(key).__name__, str(key))


@dataclass(frozen=True, slots=True, init=False)
class Map(Generic[K, V]):
  '''An immutable, sorted mapping.

  Iteration order is a property of the value, so serialisation and hashing
  never depend on insertion order.  Keys are restricted to ``str``, ``int``,
  ``bytes``, ``StorePath``, or ``Hash`` so the ordering is total.  ``Text``
  keys are rejected because two Texts can share a string but differ in
  context.
  '''

  _items: tuple[tuple[K, V], ...]

  def __init__(self, items: Iterable[tuple[K, V]] = ()) -> None:
    pairs = tuple(items)
    seen: set[K] = set()
    for key, _ in pairs:
      if key in seen:
        raise ValueError(f'duplicate map key: {key!r}')
      seen.add(key)
    ordered = tuple(sorted(pairs, key=lambda pair: _sort_key(pair[0])))
    object.__setattr__(self, '_items', ordered)

  @classmethod
  def of(cls, **values: V) -> Map[str, V]:
    '''Build a map from keyword arguments.'''
    return Map(values.items())

  @classmethod
  def from_mapping(cls, mapping: Mapping[K, V]) -> Map[K, V]:
    '''Build a map from any mapping.'''
    return cls(mapping.items())

  def __getitem__(self, key: K) -> V:
    for candidate, value in self._items:
      if candidate == key:
        return value
    raise KeyError(key)

  def get(self, key: K, default: V | None = None) -> V | None:
    '''Return the value for ``key``, or ``default``.'''
    for candidate, value in self._items:
      if candidate == key:
        return value
    return default

  def __contains__(self, key: object) -> bool:
    return any(candidate == key for candidate, _ in self._items)

  def __iter__(self) -> Iterator[K]:
    return (key for key, _ in self._items)

  def __len__(self) -> int:
    return len(self._items)

  def keys(self) -> tuple[K, ...]:
    '''Return the keys in sorted order.'''
    return tuple(key for key, _ in self._items)

  def values(self) -> tuple[V, ...]:
    '''Return the values in key order.'''
    return tuple(value for _, value in self._items)

  def items(self) -> tuple[tuple[K, V], ...]:
    '''Return the key/value pairs in sorted order.'''
    return self._items

  def __repr__(self) -> str:
    contents = ', '.join(f'{key!r}: {value!r}' for key, value in self._items)
    return f'Map({{{contents}}})'
