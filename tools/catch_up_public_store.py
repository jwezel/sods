'''Build imported SODS packages incrementally and publish them to the public cache.

This runs on the public-store build host under a systemd timer.  It builds one
package at a time
in a child process, writes outputs into the canonical /sods/store, signs and
adds missing closure paths to /srv/sods-cache, and updates paths.json
atomically.  State is persisted after every attempted package.
'''

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

DEFAULT_MANIFEST = Path(
  '/home/j/sods-import/public/sods-packages/imports/nix/imported.json'
)
DEFAULT_CACHE = Path('/srv/sods-cache')
DEFAULT_STATE = Path('/home/j/sods-import/public/public-store-state.json')
DEFAULT_KEY = Path('/home/j/.config/sods/cache.key')
DEFAULT_STORE = Path('/sods/store')
DEFAULT_DB = Path('/sods/state/db/db.sqlite')
DEFAULT_LOGS = Path('/home/j/sods-import/public/logs')
DEFAULT_MIN_FREE = 20 * 1024**3


def _load_state(path: Path) -> dict[str, Any]:
  try:
    data = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return {'cursor': None, 'packages': {}}
  if not isinstance(data, dict):
    return {'cursor': None, 'packages': {}}
  if not isinstance(data.get('packages'), dict):
    data['packages'] = {}
  if not isinstance(data.get('cursor'), str):
    data['cursor'] = None
  return data


def _write_json_atomic(path: Path, data: object) -> None:
  path.parent.mkdir(parents=True, exist_ok=True)
  temporary = path.with_name(path.name + '.tmp')
  temporary.write_text(
    json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8'
  )
  os.replace(temporary, path)


def _free_bytes(path: Path) -> int:
  probe = path
  while not probe.exists() and probe != probe.parent:
    probe = probe.parent
  try:
    return shutil.disk_usage(probe).free
  except OSError:
    return 0


def _candidates(
  names: list[str],
  state: dict[str, Any],
  *,
  now: float | None = None,
  retry_after: float = 604800,
) -> list[str]:
  now = time.time() if now is None else now
  records = state.get('packages', {})
  eligible: list[str] = []
  for name in names:
    record = records.get(name)
    if record is None:
      eligible.append(name)
      continue
    status = record.get('status')
    if status in ('built', 'excluded'):
      continue
    if status == 'failed':
      last = record.get('last_attempt_at')
      if isinstance(last, (int, float)) and now - last < retry_after:
        continue
    eligible.append(name)
  cursor = state.get('cursor')
  if cursor in names:
    start = names.index(cursor) + 1
    eligible_set = set(eligible)
    eligible = [name for name in names[start:] + names[:start] if name in eligible_set]
  return eligible


def _update_paths_manifest(
  path: Path,
  name: str,
  outputs: dict[str, str],
  closure: list[str],
  key_name: str,
) -> None:
  try:
    data = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    data = {}
  if not isinstance(data, dict):
    data = {}
  packages = list(data.get('packages', []))
  if name not in packages:
    packages.append(name)
  output_map = dict(data.get('outputs', {}))
  first_output = outputs.get('out') or sorted(outputs.values())[0]
  output_map[name] = first_output
  all_closure = sorted(set(map(str, data.get('closure', []))) | set(closure))
  updated = dict(data)
  updated.update(
    {
      'key_name': data.get('key_name', key_name),
      'output': data.get('output', first_output),
      'packages': packages,
      'outputs': output_map,
      'closure': all_closure,
    }
  )
  _write_json_atomic(path, updated)


def _parse_build_result(stdout: str) -> dict[str, Any]:
  for line in reversed(stdout.splitlines()):
    if line.startswith('PUBLIC_BUILD_RESULT '):
      value = json.loads(line.split(' ', 1)[1])
      if isinstance(value, dict):
        return value
  raise ValueError('child did not return PUBLIC_BUILD_RESULT')


UNFREE_MARKERS = (
  'unfree',
  'proprietary',
  'cc-by-nc',
  'cc-by-nd',
  'sspl',
  'busl',
  'elastic-',
  'commons-clause',
  'noncommercial',
  'non-commercial',
)
GENERIC_SOURCE_NAMES = frozenset({'source', 'src', 'archive', 'file', 'download'})


def _license_allowed(
  license_text: str | None, license_free: bool | None = None
) -> bool:
  '''Return whether a package license is safe to publish publicly.'''
  if license_free is not None:
    return license_free is True
  text = (license_text or '').strip()
  if not text:
    return False
  lowered = text.lower()
  return not any(marker in lowered for marker in UNFREE_MARKERS)


def _package_allowed(package: Any) -> bool:
  return _license_allowed(
    getattr(package, 'license', '') or '',
    getattr(package, 'license_free', None),
  )


def _package_graph(package: Any) -> list[Any]:
  '''Return all packages in a package's input/builder graph.'''
  packages: list[Any] = []
  seen: set[str] = set()
  stack = [package]
  while stack:
    current = stack.pop()
    key = str(getattr(current, 'store_name', id(current)))
    if key in seen:
      continue
    seen.add(key)
    packages.append(current)
    for dependency in (
      *getattr(current, 'inputs', ()),
      *getattr(current, 'native_inputs', ()),
    ):
      stack.append(dependency)
    builder = getattr(current, 'builder', None)
    if builder is not None:
      stack.append(builder)
  return packages


def _root_names(manifest: dict[str, Any]) -> list[str]:
  '''Return sorted manifest keys that are not graph dependency entries.'''
  return sorted(
    name
    for name, entry in manifest.items()
    if not (
      isinstance(entry, dict) and str(entry.get('attr', '')).startswith('dependency:')
    )
  )


def _source_filename(
  origin: Any, digest: str, sources_dir: Path, seen: dict[str, str]
) -> str:
  '''Choose a unique, deterministic cache filename for a source origin.'''
  hex_digest = digest.split(':', 1)[-1][:16]
  candidate = str(origin.name)
  if candidate in GENERIC_SOURCE_NAMES:
    candidate = f'{hex_digest}-{candidate}'
  if candidate in seen and seen[candidate] != digest:
    candidate = f'{hex_digest}-{origin.name}'
  if candidate not in seen and (sources_dir / candidate).exists():
    candidate = f'{hex_digest}-{origin.name}'
  while candidate in seen and seen[candidate] != digest:
    candidate = f'{hex_digest}-{candidate}'
  while candidate not in seen and (sources_dir / candidate).exists():
    candidate = f'{hex_digest}-{candidate}'
  return candidate


def _publish_package_sources(package: Any, store: Any, cache_dir: Path) -> None:
  '''Publish all source origins in a package graph and merge SOURCES.json.'''
  sources_dir = cache_dir / 'sources'
  sources_dir.mkdir(parents=True, exist_ok=True)
  manifest_path = sources_dir / 'SOURCES.json'
  try:
    data = json.loads(manifest_path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    data = {'packages': [], 'sources': []}
  if not isinstance(data, dict):
    data = {'packages': [], 'sources': []}
  packages = list(data.get('packages', []))
  entries = list(data.get('sources', []))
  seen: dict[str, str] = {}
  for entry in entries:
    if not isinstance(entry, dict):
      continue
    filename = str(entry.get('filename') or entry.get('name') or '')
    if filename:
      seen[filename] = str(entry.get('sha256', ''))
  for candidate in _package_graph(package):
    candidate_name = str(candidate.store_name)
    if candidate_name not in packages:
      packages.append(candidate_name)
    origins: list[Any] = []
    if getattr(candidate, 'source', None) is not None:
      origins.append(candidate.source)
    origins.extend(getattr(candidate, 'sources', ()))
    if getattr(candidate, 'fixed_origin', None) is not None:
      origins.append(candidate.fixed_origin)
    for origin in origins:
      store_path = origin.store_path(store.store_dir)
      digest = origin.sha256.render()
      source = Path(store_path.path)
      if not source.exists():
        raise FileNotFoundError(f'source is missing from the store: {store_path}')
      filename = _source_filename(origin, digest, sources_dir, seen)
      target = sources_dir / filename
      if seen.get(filename) != digest:
        if target.exists():
          if source.is_dir():
            shutil.rmtree(target)
          else:
            target.unlink()
        if source.is_dir():
          shutil.copytree(source, target)
        else:
          shutil.copy2(source, target)
        seen[filename] = digest
        entries.append(
          {
            'package': candidate_name,
            'name': filename,
            'filename': filename,
            'original_name': str(origin.name),
            'method': origin.method,
            'sha256': digest,
            'urls': list(origin.endpoints()),
            'local_path': str(origin.path) if origin.path is not None else None,
            'store_path': str(store_path),
          }
        )
  _write_json_atomic(manifest_path, {'packages': packages, 'sources': entries})


def _build_one(name: str, arguments: argparse.Namespace) -> int:
  from sods.core.storepath import StorePath
  from sods.engine.build import BuildEngine
  from sods.engine.sandbox import BwrapSandbox
  from sods.lang.plan import PackagePlan
  from sods.pkgs import PACKAGES
  from sods.store.store import LocalStore
  from sods.subst.cache import LocalBinaryCache
  from sods.subst.ed25519 import SigningKey
  from sods.subst.narinfo import NarInfo

  if name not in PACKAGES:
    print(f'unknown package: {name}', file=sys.stderr)
    return 2
  package = PACKAGES[name]
  for candidate in _package_graph(package):
    if not _package_allowed(candidate):
      license_text = getattr(candidate, 'license', '') or 'unknown'
      print(
        'PUBLIC_BUILD_RESULT '
        + json.dumps(
          {
            'excluded': True,
            'reason': f'license: {candidate.store_name}: {license_text}',
          },
          sort_keys=True,
        ),
        flush=True,
      )
      return 0
  arguments.log_dir.mkdir(parents=True, exist_ok=True)
  with LocalStore(str(arguments.store_dir), arguments.db) as store:
    plan = PackagePlan(store)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=arguments.log_dir)
    result = engine.build(plan.derivation(package))
    outputs = {output: str(path) for output, path in result.outputs.items()}
    closure = sorted(
      (str(path) for path in store.closure(result.outputs.values())),
      key=str,
    )
    key = SigningKey(bytes.fromhex(arguments.key.read_text(encoding='utf-8').strip()))
    cache = LocalBinaryCache(
      arguments.cache_dir,
      signing_key=key,
      key_name=arguments.key_name,
    )
    _publish_package_sources(package, store, arguments.cache_dir)
    for raw in closure:
      path = StorePath.parse(raw, store.store_dir)
      narinfo_path = arguments.cache_dir / f'{path.hash_part}.narinfo'
      if narinfo_path.is_file():
        try:
          existing = NarInfo.parse(
            narinfo_path.read_text(encoding='utf-8'), store.store_dir
          )
          if (arguments.cache_dir / existing.url).is_file():
            continue
        except Exception:
          pass
      cache.add(store, path, compression='xz')
  print(
    'PUBLIC_BUILD_RESULT '
    + json.dumps({'outputs': outputs, 'closure': closure}, sort_keys=True),
    flush=True,
  )
  return 0


def run_catch_up(
  *,
  imported_manifest: Path,
  state_path: Path,
  store_dir: Path,
  db: Path,
  cache_dir: Path,
  log_dir: Path,
  key_path: Path,
  key_name: str,
  max_seconds: int,
  max_packages: int,
  package_timeout: int,
  retry_after: int,
  min_free_bytes: int = DEFAULT_MIN_FREE,
  only: list[str] | None = None,
  runner: Callable[[str], subprocess.CompletedProcess[str]] | None = None,
  monotonic: Callable[[], float] = time.monotonic,
  now_func: Callable[[], float] = time.time,
) -> dict[str, int]:
  manifest = json.loads(imported_manifest.read_text(encoding='utf-8'))
  if not isinstance(manifest, dict):
    raise ValueError('imported manifest must be a JSON object')
  names = sorted(only if only is not None else _root_names(manifest))
  state = _load_state(state_path)
  deadline = monotonic() + max_seconds
  attempted: set[str] = set()
  built = 0
  excluded = 0
  failed = 0
  while True:
    if monotonic() >= deadline or _free_bytes(store_dir) < min_free_bytes:
      break
    if max_packages and len(attempted) >= max_packages:
      break
    ordered = [
      name
      for name in _candidates(names, state, now=now_func(), retry_after=retry_after)
      if name not in attempted
    ]
    if not ordered:
      break
    name = ordered[0]
    attempted.add(name)
    state['cursor'] = name
    previous = state['packages'].get(name, {})
    try:
      if runner is None:
        command = [
          sys.executable,
          str(Path(__file__).resolve()),
          '--build-one',
          name,
          '--store-dir',
          str(store_dir),
          '--db',
          str(db),
          '--cache-dir',
          str(cache_dir),
          '--log-dir',
          str(log_dir),
          '--key',
          str(key_path),
          '--key-name',
          key_name,
        ]
        completed = subprocess.run(
          command,
          capture_output=True,
          text=True,
          check=False,
          timeout=package_timeout,
        )
      else:
        completed = runner(name)
    except subprocess.TimeoutExpired:
      state['packages'][name] = {
        **previous,
        'status': 'failed',
        'error': f'timed out after {package_timeout}s',
        'attempts': int(previous.get('attempts', 0)) + 1,
        'last_attempt_at': now_func(),
      }
      failed += 1
      _write_json_atomic(state_path, state)
      continue
    if completed.returncode == 0:
      try:
        result = _parse_build_result(completed.stdout)
        if result.get('excluded'):
          state['packages'][name] = {
            'status': 'excluded',
            'reason': str(result.get('reason', 'excluded by launch policy')),
            'attempts': int(previous.get('attempts', 0)) + 1,
            'last_attempt_at': now_func(),
          }
          excluded += 1
        else:
          outputs = result['outputs']
          closure = result['closure']
          if not isinstance(outputs, dict) or not isinstance(closure, list):
            raise ValueError('invalid build result')
          _update_paths_manifest(
            cache_dir / 'paths.json',
            name,
            {str(k): str(v) for k, v in outputs.items()},
            [str(value) for value in closure],
            key_name,
          )
          state['packages'][name] = {
            'status': 'built',
            'outputs': outputs,
            'attempts': int(previous.get('attempts', 0)) + 1,
            'last_attempt_at': now_func(),
          }
          built += 1
      except (OSError, ValueError, KeyError, TypeError) as error:
        state['packages'][name] = {
          **previous,
          'status': 'failed',
          'error': f'cannot publish result: {error}',
          'attempts': int(previous.get('attempts', 0)) + 1,
          'last_attempt_at': now_func(),
        }
        failed += 1
    else:
      detail = (completed.stderr or completed.stdout or '').strip()
      state['packages'][name] = {
        **previous,
        'status': 'failed',
        'error': detail[-2000:] or f'exit status {completed.returncode}',
        'attempts': int(previous.get('attempts', 0)) + 1,
        'last_attempt_at': now_func(),
      }
      failed += 1
    _write_json_atomic(state_path, state)
  return {
    'attempted': len(attempted),
    'built': built,
    'excluded': excluded,
    'failed': failed,
  }


def _parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--imported-manifest', type=Path, default=DEFAULT_MANIFEST)
  parser.add_argument('--state', type=Path, default=DEFAULT_STATE)
  parser.add_argument('--store-dir', type=Path, default=DEFAULT_STORE)
  parser.add_argument('--db', type=Path, default=DEFAULT_DB)
  parser.add_argument('--cache-dir', type=Path, default=DEFAULT_CACHE)
  parser.add_argument('--log-dir', type=Path, default=DEFAULT_LOGS)
  parser.add_argument('--key', type=Path, default=DEFAULT_KEY)
  parser.add_argument('--key-name', default='sods-cache-1')
  parser.add_argument('--max-seconds', type=int, default=25200)
  parser.add_argument('--max-packages', type=int, default=0)
  parser.add_argument('--package-timeout', type=int, default=7200)
  parser.add_argument('--retry-after', type=int, default=604800)
  parser.add_argument('--min-free-bytes', type=int, default=DEFAULT_MIN_FREE)
  parser.add_argument('--package', action='append', default=[])
  parser.add_argument('--build-one', metavar='PACKAGE')
  return parser


def main(argv: list[str] | None = None) -> int:
  arguments = _parser().parse_args(argv)
  if arguments.build_one is not None:
    return _build_one(arguments.build_one, arguments)
  arguments.state.parent.mkdir(parents=True, exist_ok=True)
  lock_path = arguments.state.with_name(arguments.state.name + '.lock')
  with lock_path.open('w', encoding='utf-8') as lock:
    try:
      fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
      print('catch-up: another public-store run is active', flush=True)
      return 0
    summary = run_catch_up(
      imported_manifest=arguments.imported_manifest,
      state_path=arguments.state,
      store_dir=arguments.store_dir,
      db=arguments.db,
      cache_dir=arguments.cache_dir,
      log_dir=arguments.log_dir,
      key_path=arguments.key,
      key_name=arguments.key_name,
      max_seconds=arguments.max_seconds,
      max_packages=arguments.max_packages,
      package_timeout=arguments.package_timeout,
      retry_after=arguments.retry_after,
      min_free_bytes=arguments.min_free_bytes,
      only=arguments.package or None,
    )
  print(json.dumps(summary, sort_keys=True), flush=True)
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
