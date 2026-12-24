'''Tests for tools/nix_blacklist.py.'''

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parents[1]
REV = 'a' * 40


def _load_tool() -> ModuleType:
  path = ROOT / 'tools' / 'nix_blacklist.py'
  spec = importlib.util.spec_from_file_location('nix_blacklist_tool', path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules['nix_blacklist_tool'] = module
  spec.loader.exec_module(module)
  return module


def test_shipped_blacklist_filters_aarch_platforms() -> None:
  tool = _load_tool()
  filters = tool.load_filters(ROOT)  # type: ignore[attr-defined]
  assert filters == ({'metadata.platforms': {'startswith': 'aarch'}},)
  record = {'metadata': {'platforms': ['aarch64-darwin']}}
  assert tool.match_filter(filters, record) == {  # type: ignore[attr-defined]
    'metadata.platforms': {'startswith': 'aarch'}
  }
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': ['aarch64-linux']}}
    )
    == filters[0]
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': ['x86_64-linux']}}
    )
    is None
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': ['aarch64-darwin', 'x86_64-linux']}}
    )
    is None
  )


def test_startswith_operator_matches_aarch_strings_and_lists() -> None:
  tool = _load_tool()
  filters = ({'metadata.platforms': {'startswith': 'aarch'}},)
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': 'aarch64-darwin'}}
    )
    == filters[0]
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': ['aarch64-linux', 'aarch64-darwin']}}
    )
    == filters[0]
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': ['aarch64-linux', 'x86_64-linux']}}
    )
    is None
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'metadata': {'platforms': []}}
    )
    is None
  )


def test_match_filter_supports_scalar_lists_and_multiple_conditions() -> None:
  tool = _load_tool()
  filters = (
    {'metadata.platforms': 'aarch64-darwin'},
    {'attr': 'blocked', 'metadata.license': ['MIT', 'Apache-2.0']},
  )
  assert (
    tool.match_filter(filters, {'metadata': {'platforms': 'aarch64-darwin'}})  # type: ignore[attr-defined]
    == filters[0]
  )
  assert (
    tool.match_filter(filters, {'metadata': {'platforms': ['aarch64-darwin']}})  # type: ignore[attr-defined]
    == filters[0]
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters,
      {
        'attr': 'blocked',
        'metadata': {'license': ['MIT', 'Apache-2.0']},
      },
    )
    == filters[1]
  )
  assert (
    tool.match_filter(  # type: ignore[attr-defined]
      filters, {'attr': 'blocked', 'metadata': {'license': ['MIT']}}
    )
    is None
  )
  assert tool.match_filter(filters, {'metadata': {}}) is None  # type: ignore[attr-defined]


def test_load_filters_rejects_invalid_config(tmp_path: Path) -> None:
  tool = _load_tool()
  path = tmp_path / 'imports/nix/blacklist.json'
  path.parent.mkdir(parents=True)
  path.write_text(json.dumps({'filters': [{'metadata.platforms': 'aarch64-darwin'}]}))
  assert tool.load_filters(tmp_path) == (  # type: ignore[attr-defined]
    {'metadata.platforms': 'aarch64-darwin'},
  )
  path.write_text(
    json.dumps({'filters': [{'metadata.platforms': {'endswith': 'darwin'}}]})
  )
  with pytest.raises(ValueError, match='invalid operator'):
    tool.load_filters(tmp_path)  # type: ignore[attr-defined]
  path.write_text(json.dumps({'filters': 'not a list'}))
  with pytest.raises(ValueError, match='invalid blacklist'):
    tool.load_filters(tmp_path)  # type: ignore[attr-defined]


def test_prune_queue_removes_matching_entries_and_records_blacklist(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  output = tmp_path / 'output'
  queue = output / 'imports/queue/nix'
  queue.mkdir(parents=True)
  matching = {
    'attr': 'aerospace',
    'nixpkgs_rev': REV,
    'status': 'unsupported-platform',
    'error': 'aerospace: not available on host',
    'metadata': {'platforms': ['aarch64-darwin']},
  }
  other = {
    'attr': 'linux-only',
    'nixpkgs_rev': REV,
    'status': 'unsupported-platform',
    'error': 'linux-only: not available on host',
    'metadata': {'platforms': ['x86_64-linux']},
  }
  (queue / 'aerospace.json').write_text(json.dumps(matching), encoding='utf-8')
  (queue / 'linux_only.json').write_text(json.dumps(other), encoding='utf-8')
  filters = tool.load_filters(ROOT)  # type: ignore[attr-defined]
  removed = tool.prune_queue(output, filters)  # type: ignore[attr-defined]
  assert removed == ['aerospace']
  assert not (queue / 'aerospace.json').exists()
  assert (queue / 'linux_only.json').is_file()
  entries = tool.load_blacklisted(output)  # type: ignore[attr-defined]
  assert entries == {
    'aerospace': {
      'attr': 'aerospace',
      'filter': {'metadata.platforms': {'startswith': 'aarch'}},
      'nixpkgs_rev': REV,
    }
  }
