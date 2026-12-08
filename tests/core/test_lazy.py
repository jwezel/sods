from __future__ import annotations

import pytest

from sods.core.errors import CycleError
from sods.core.lazy import Lazy


def test_force_memoises() -> None:
  calls = 0

  def compute() -> int:
    nonlocal calls
    calls += 1
    return 42

  lazy = Lazy(compute)
  assert not lazy.forced
  assert lazy.force() == 42
  assert lazy.force() == 42
  assert calls == 1
  assert lazy.forced


def test_of_and_map() -> None:
  assert Lazy.of(2).force() == 2
  assert Lazy.of(2).map(lambda value: value * 3).force() == 6


def test_self_reference_is_detected() -> None:
  box: list[Lazy[int]] = []
  box.append(Lazy(lambda: box[0].force()))
  with pytest.raises(CycleError):
    box[0].force()


def test_repr_does_not_force() -> None:
  lazy = Lazy(lambda: 1 / 0)
  assert repr(lazy) == 'Lazy(<unforced>)'
