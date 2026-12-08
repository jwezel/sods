'''Shared pytest configuration.'''

from __future__ import annotations

import pytest


def pytest_collection_modifyitems(
  config: pytest.Config, items: list[pytest.Item]
) -> None:
  '''Skip network tests unless they were explicitly selected with ``-m network``.'''
  if config.getoption('markexpr') == 'network':
    return
  skip = pytest.mark.skip(reason='network test; select with -m network')
  for item in items:
    if 'network' in item.keywords:
      item.add_marker(skip)
