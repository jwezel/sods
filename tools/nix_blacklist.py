#!/usr/bin/env python3
'''Load and apply configurable blacklist filters for Nix imports.'''

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BLACKLIST_PATH = Path('imports/nix/blacklist.json')
BLACKLISTED_PATH = Path('imports/nix/blacklisted.json')


def _blacklist_path(repo_root: Path) -> Path:
  return repo_root / BLACKLIST_PATH


def _blacklisted_path(output_repo: Path) -> Path:
  return output_repo / BLACKLISTED_PATH


def load_filters(repo_root: Path) -> tuple[dict[str, Any], ...]:
  '''Return the configured blacklist filters from the code repository.'''
  path = _blacklist_path(repo_root)
  if not path.is_file():
    return ()
  try:
    raw = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError) as error:
    raise ValueError(f'invalid blacklist {path}: {error}') from error
  if not isinstance(raw, dict):
    raise ValueError(f'invalid blacklist {path}: expected an object')
  raw_filters = raw.get('filters')
  if not isinstance(raw_filters, list):
    raise ValueError(f'invalid blacklist {path}: "filters" must be a list')
  filters: list[dict[str, Any]] = []
  for number, item in enumerate(raw_filters, 1):
    if not isinstance(item, dict) or not item:
      raise ValueError(
        f'invalid blacklist {path}: filter {number} must be a non-empty object'
      )
    if not all(isinstance(field, str) and field.strip() for field in item):
      raise ValueError(
        f'invalid blacklist {path}: filter {number} has an invalid field name'
      )
    for field, expected in item.items():
      if isinstance(expected, dict) and (
        set(expected) != {'startswith'} or not isinstance(expected['startswith'], str)
      ):
        raise ValueError(
          f'invalid blacklist {path}: filter {number} field {field!r} '
          'has an invalid operator'
        )
    filters.append(dict(item))
  return tuple(filters)


def _lookup(data: Any, field: str) -> tuple[bool, Any]:
  '''Resolve a dotted field path in JSON-like data.'''
  value = data
  for part in field.split('.'):
    if not part:
      return False, None
    if isinstance(value, dict):
      if part not in value:
        return False, None
      value = value[part]
    elif isinstance(value, list):
      try:
        index = int(part)
      except ValueError:
        return False, None
      if not (-len(value) <= index < len(value)):
        return False, None
      value = value[index]
    else:
      return False, None
  return True, value


def _matches_value(actual: Any, expected: Any) -> bool:
  '''Compare a data field with a filter value.

  Nixpkgs metadata stores ``platforms`` as a list, so the expression
  ``metadata.platforms == "aarch64-darwin"`` also matches the singleton list
  ``["aarch64-darwin"]`` (a platform-only package).  Multi-platform lists do
  not equal the scalar value, and list expectations require exact equality.
  '''
  if actual == expected:
    return True
  if (
    isinstance(actual, list)
    and not isinstance(expected, list)
    and len(actual) == 1
    and actual[0] == expected
  ):
    return True
  return False


def _matches_condition(actual: Any, expected: Any) -> bool:
  '''Match an equality value or an operator object such as ``startswith``.'''
  if isinstance(expected, dict):
    prefix = expected.get('startswith')
    if isinstance(prefix, str):
      if isinstance(actual, str):
        return actual.startswith(prefix)
      if isinstance(actual, list) and actual:
        return all(isinstance(item, str) and item.startswith(prefix) for item in actual)
    return False
  return _matches_value(actual, expected)


def match_filter(
  filters: tuple[dict[str, Any], ...] | list[dict[str, Any]],
  data: Any,
) -> dict[str, Any] | None:
  '''Return the first filter whose conditions all match ``data``.'''
  for rule in filters:
    matched = True
    for field, expected in rule.items():
      found, actual = _lookup(data, field)
      if not found or not _matches_condition(actual, expected):
        matched = False
        break
    if matched:
      return rule
  return None


def load_blacklisted(output_repo: Path) -> dict[str, dict[str, Any]]:
  '''Return previously blacklisted attrs recorded for the output repository.'''
  path = _blacklisted_path(output_repo)
  if not path.is_file():
    return {}
  try:
    raw = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError) as error:
    raise ValueError(f'invalid blacklisted registry {path}: {error}') from error
  if not isinstance(raw, dict):
    raise ValueError(f'invalid blacklisted registry {path}: expected an object')
  entries: dict[str, dict[str, Any]] = {}
  for attr, entry in raw.items():
    if not isinstance(attr, str) or not isinstance(entry, dict):
      raise ValueError(f'invalid blacklisted registry {path}: bad entry {attr!r}')
    entries[attr] = entry
  return entries


def _write_blacklisted(output_repo: Path, entries: dict[str, dict[str, Any]]) -> None:
  path = _blacklisted_path(output_repo)
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(
    json.dumps(entries, indent=2, sort_keys=True) + '\n', encoding='utf-8'
  )


def record_blacklisted(
  output_repo: Path,
  attr: str,
  revision: str,
  rule: dict[str, Any],
) -> bool:
  '''Record a blacklisted attr so future batches do not re-evaluate it.'''
  entries = load_blacklisted(output_repo)
  entry = {'attr': attr, 'nixpkgs_rev': revision, 'filter': rule}
  if entries.get(attr) == entry:
    return False
  entries[attr] = entry
  _write_blacklisted(output_repo, entries)
  return True


def prune_queue(
  output_repo: Path,
  filters: tuple[dict[str, Any], ...] | list[dict[str, Any]],
) -> list[str]:
  '''Remove matching entries from the queue and record them as blacklisted.'''
  if not filters:
    return []
  queue_dir = output_repo / 'imports' / 'queue' / 'nix'
  if not queue_dir.is_dir():
    return []
  removed: list[str] = []
  entries = load_blacklisted(output_repo)
  changed = False
  for path in sorted(queue_dir.glob('*.json')):
    try:
      data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      continue
    if not isinstance(data, dict):
      continue
    rule = match_filter(filters, data)
    if rule is None:
      continue
    attr = data.get('attr')
    revision = data.get('nixpkgs_rev')
    path.unlink()
    if isinstance(attr, str) and attr and isinstance(revision, str) and revision:
      removed.append(attr)
      entries[attr] = {'attr': attr, 'nixpkgs_rev': revision, 'filter': rule}
      changed = True
    else:
      removed.append(path.stem)
  if changed:
    _write_blacklisted(output_repo, entries)
  return removed
