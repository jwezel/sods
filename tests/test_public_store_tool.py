'''Tests for the public SODS store catch-up tool.'''

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).parents[1]


def _load_tool() -> ModuleType:
  path = ROOT / 'tools' / 'catch_up_public_store.py'
  spec = importlib.util.spec_from_file_location('catch_up_public_store', path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules['catch_up_public_store'] = module
  spec.loader.exec_module(module)
  return module


def test_candidates_skip_built_and_cool_failed_packages() -> None:
  tool = _load_tool()
  state = {
    'cursor': None,
    'packages': {
      'built': {'status': 'built'},
      'failed': {'status': 'failed', 'last_attempt_at': 900.0},
    },
  }
  names = ['a', 'built', 'failed']
  assert tool._candidates(names, state, now=1000.0, retry_after=500.0) == ['a']
  assert tool._candidates(names, state, now=1200.0, retry_after=500.0) == ['a']

  state['packages']['failed']['last_attempt_at'] = 1.0
  assert tool._candidates(names, state, now=1200.0, retry_after=500.0) == [
    'a',
    'failed',
  ]


def test_candidates_resume_after_cursor() -> None:
  tool = _load_tool()
  state = {'cursor': 'b', 'packages': {}}
  assert tool._candidates(['a', 'b', 'c'], state) == ['c', 'a', 'b']


def test_update_paths_manifest_preserves_existing_stage4_entries(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  manifest = tmp_path / 'paths.json'
  manifest.write_text(
    json.dumps(
      {
        'key_name': 'sods-cache-1',
        'packages': ['bash-stage4'],
        'output': '/sods/store/bash-old',
        'outputs': {'bash-stage4': '/sods/store/bash-old'},
        'closure': ['/sods/store/bash-old'],
      }
    ),
    encoding='utf-8',
  )
  tool._update_paths_manifest(
    manifest,
    'demo',
    {'out': '/sods/store/demo-1'},
    ['/sods/store/demo-1', '/sods/store/demo-dep'],
    'sods-cache-1',
  )
  data = json.loads(manifest.read_text(encoding='utf-8'))
  assert data['key_name'] == 'sods-cache-1'
  assert 'bash-stage4' in data['packages']
  assert 'demo' in data['packages']
  assert data['outputs']['bash-stage4'] == '/sods/store/bash-old'
  assert data['outputs']['demo'] == '/sods/store/demo-1'
  assert '/sods/store/demo-dep' in data['closure']


def test_run_catch_up_records_success_and_failure(tmp_path: Path) -> None:
  tool = _load_tool()
  manifest = tmp_path / 'imported.json'
  manifest.write_text(json.dumps({'demo': {}, 'bad': {}}), encoding='utf-8')
  cache = tmp_path / 'cache'
  cache.mkdir()
  state_path = tmp_path / 'state.json'
  runs: list[str] = []

  def runner(name: str) -> subprocess.CompletedProcess[str]:
    runs.append(name)
    if name == 'bad':
      return subprocess.CompletedProcess(['build'], 1, '', 'boom')
    result = {
      'outputs': {'out': '/sods/store/demo-1'},
      'closure': ['/sods/store/demo-1'],
    }
    return subprocess.CompletedProcess(
      ['build'],
      0,
      'PUBLIC_BUILD_RESULT ' + json.dumps(result) + '\n',
      '',
    )

  summary = tool.run_catch_up(
    imported_manifest=manifest,
    state_path=state_path,
    store_dir=tmp_path / 'store',
    db=tmp_path / 'db.sqlite',
    cache_dir=cache,
    log_dir=tmp_path / 'logs',
    key_path=tmp_path / 'missing.key',
    key_name='sods-cache-1',
    max_seconds=60,
    max_packages=2,
    package_timeout=10,
    retry_after=3600,
    min_free_bytes=0,
    runner=runner,
    monotonic=lambda: 0.0,
    now_func=lambda: 1.0,
  )

  assert summary == {'attempted': 2, 'built': 1, 'failed': 1}
  state = json.loads(state_path.read_text(encoding='utf-8'))
  assert state['packages']['demo']['status'] == 'built'
  assert state['packages']['bad']['status'] == 'failed'
  assert state['cursor'] == 'demo'
  assert runs == ['bad', 'demo']
