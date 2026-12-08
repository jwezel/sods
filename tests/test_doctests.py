'''Run the doctests in the pure core.

The core modules use doctests as executable documentation; this makes them part
of the normal test run and the pre-commit hook.
'''

from __future__ import annotations

import doctest
from types import ModuleType

import pytest

from sods.core import base32, canon, values

MODULES = (base32, canon, values)


@pytest.mark.parametrize('module', MODULES, ids=lambda module: module.__name__)
def test_module_doctests(module: ModuleType) -> None:
  result = doctest.testmod(module, verbose=False)
  assert result.failed == 0, f'{result.failed} doctest failure(s) in {module.__name__}'
