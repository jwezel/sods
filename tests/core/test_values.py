from __future__ import annotations

import pytest
from dataclasses import FrozenInstanceError

from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import Map, record


def test_map_is_sorted_by_key() -> None:
  mapping = Map([('b', 2), ('a', 1), ('c', 3)])
  assert mapping.keys() == ('a', 'b', 'c')
  assert mapping.values() == (1, 2, 3)


def test_map_lookup_and_membership() -> None:
  mapping = Map.of(one=1, two=2)
  assert mapping['one'] == 1
  assert mapping.get('missing') is None
  assert mapping.get('missing', 42) == 42
  assert 'two' in mapping
  assert 'three' not in mapping
  assert len(mapping) == 2


def test_map_rejects_duplicate_keys() -> None:
  with pytest.raises(ValueError):
    Map([('a', 1), ('a', 2)])


def test_map_rejects_keys_without_a_total_order() -> None:
  first = Text('same', frozenset({StorePath('0' * 32, 'a')}))
  second = Text('same', frozenset({StorePath('1' * 32, 'b')}))
  with pytest.raises(TypeError):
    Map([(first, 1), (second, 2)])
  with pytest.raises(TypeError):
    Map([(1.5, 1)])


def test_map_is_hashable_and_structurally_equal() -> None:
  assert Map.of(b=2, a=1) == Map.of(a=1, b=2)
  assert hash(Map.of(b=2, a=1)) == hash(Map.of(a=1, b=2))


def test_map_is_immutable() -> None:
  mapping = Map.of(a=1)
  with pytest.raises(FrozenInstanceError):
    mapping._items = ()  # type: ignore[misc]
  with pytest.raises(TypeError):
    mapping['b'] = 2  # type: ignore[index]


def test_record_is_frozen_and_structural() -> None:
  @record
  class Point:
    x: int
    y: int

  point = Point(1, 2)
  assert point == Point(1, 2)
  assert point != Point(2, 1)
  with pytest.raises(FrozenInstanceError):
    point.x = 3  # type: ignore[misc]
