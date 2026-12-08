from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

import pytest

from sods.core.canon import write_canonical
from sods.core.errors import CanonicalError
from sods.core.hashing import Hash, sha256
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import Map

ZERO_HASH = '0' * 32


@dataclass(frozen=True)
class Point:
  x: int
  y: int


@dataclass(frozen=True)
class CachedPoint:
  x: int
  cache: int = field(init=False, compare=False, default=0)


@dataclass(frozen=True)
class NamedPoint:
  canonical_name: ClassVar[str] = 'named-point'
  x: int


def test_scalars_and_sequences() -> None:
  assert write_canonical(['a', 1, True, None]) == b'("a" 1 #t nil)'


def test_strings_are_escaped() -> None:
  assert write_canonical('a"b\\c\n\t\r') == b'"a\\"b\\\\c\\n\\t\\r"'
  assert write_canonical('\x00') == b'"\\x00"'


def test_mappings_are_sorted_independently_of_insertion_order() -> None:
  first = write_canonical(Map([('b', 2), ('a', 1)]))
  second = write_canonical(Map([('a', 1), ('b', 2)]))
  assert first == second == b'(("a" 1) ("b" 2))'
  assert write_canonical({'b': 2, 'a': 1}) == first


def test_store_paths_and_hashes_have_a_canonical_form() -> None:
  path = StorePath(ZERO_HASH, 'hello')
  assert write_canonical(path) == f'"{path}"'.encode()
  hashed = sha256(b'')
  assert write_canonical(hashed) == (f'(hash "sha256" "{hashed.hexdigest}")'.encode())


def test_text_serialises_its_content_and_not_its_context() -> None:
  path = StorePath(ZERO_HASH, 'dep')
  assert write_canonical(Text('x', frozenset({path}))) == b'"x"'


def test_records_serialise_fields_in_sorted_order() -> None:
  assert write_canonical(Point(1, 2)) == b'(Point (x 1) (y 2))'


def test_records_ignore_non_identity_fields() -> None:
  first = CachedPoint(1)
  second = CachedPoint(1)
  object.__setattr__(second, 'cache', 99)
  assert write_canonical(first) == write_canonical(second)
  assert write_canonical(first) == b'(CachedPoint (x 1))'


def test_records_can_declare_a_canonical_name() -> None:
  assert write_canonical(NamedPoint(1)) == b'(named-point (x 1))'


def test_local_records_need_a_canonical_name() -> None:
  @dataclass(frozen=True)
  class Local:
    x: int

  with pytest.raises(CanonicalError):
    write_canonical(Local(1))


def test_floats_are_forbidden() -> None:
  with pytest.raises(CanonicalError):
    write_canonical(1.5)


def test_unknown_values_are_rejected() -> None:
  with pytest.raises(CanonicalError):
    write_canonical(object())
