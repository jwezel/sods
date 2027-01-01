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

  assert summary == {'attempted': 2, 'built': 1, 'excluded': 0, 'failed': 1}
  state = json.loads(state_path.read_text(encoding='utf-8'))
  assert state['packages']['demo']['status'] == 'built'
  assert state['packages']['bad']['status'] == 'failed'
  assert state['cursor'] == 'demo'
  assert runs == ['bad', 'demo']


def test_license_gate_excludes_unfree_and_unknown() -> None:
  tool = _load_tool()
  assert tool._license_allowed('MIT') is True
  assert tool._license_allowed('Apache-2.0 OR MIT') is True
  assert tool._license_allowed('Unfree') is False
  assert tool._license_allowed('unfreeRedistributable') is False
  assert tool._license_allowed('CC-BY-NC-4.0') is False
  assert tool._license_allowed('CC-BY-ND-3.0') is False
  assert tool._license_allowed('SSPL-1.0') is False
  assert tool._license_allowed('BUSL-1.1') is False
  assert tool._license_allowed('Elastic-2.0') is False
  assert tool._license_allowed('MIT', False) is False
  assert tool._license_allowed('MIT', True) is True
  assert tool._license_allowed('') is False
  assert tool._license_allowed(None) is False


def test_package_graph_checks_dependency_licenses() -> None:
  tool = _load_tool()
  from sods.pkgs.package import Package

  dependency = Package('dep', '1', license='Unfree')
  root = Package('root', '1', license='MIT', inputs=(dependency,))
  graph = tool._package_graph(root)
  assert {package.name for package in graph} == {'root', 'dep'}
  assert tool._package_allowed(root) is True
  assert tool._package_allowed(dependency) is False


def test_dependency_manifest_entries_are_not_root_candidates() -> None:
  tool = _load_tool()
  manifest = {
    'root': {'attr': 'root'},
    'dep': {'attr': 'dependency:/nix/store/abc-foo.drv'},
  }
  assert tool._root_names(manifest) == ['root']


def test_candidates_skip_excluded_packages() -> None:
  tool = _load_tool()
  state = {'cursor': None, 'packages': {'proprietary': {'status': 'excluded'}}}
  assert tool._candidates(['a', 'proprietary'], state) == ['a']


def test_publish_package_sources_merges_into_sources_manifest(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  from sods.core.hashing import sha256
  from sods.pkgs.origin import Origin
  from sods.pkgs.package import Package
  from sods.store.store import LocalStore

  source = tmp_path / 'demo-1.0.tar.gz'
  source.write_bytes(b'demo source\n')
  store_dir = tmp_path / 'store'
  cache = tmp_path / 'cache'
  sources = cache / 'sources'
  sources.mkdir(parents=True)
  (sources / 'SOURCES.json').write_text(
    '{"packages": ["stage4"], "sources": []}\n', encoding='utf-8'
  )
  with LocalStore(str(store_dir), tmp_path / 'db.sqlite') as store:
    store.add_path_to_store('demo-1.0.tar.gz', source, recursive=False)
    origin = Origin(
      'demo-1.0.tar.gz', sha256(b'demo source\n'), url='https://example.org/demo'
    )
    package = Package('demo', '1.0', source=origin)
    tool._publish_package_sources(package, store, cache)

  data = json.loads((sources / 'SOURCES.json').read_text(encoding='utf-8'))
  assert 'stage4' in data['packages']
  assert 'demo-1.0' in data['packages']
  assert any(item['name'] == 'demo-1.0.tar.gz' for item in data['sources'])
  assert (sources / 'demo-1.0.tar.gz').is_file()


def test_publish_package_sources_avoids_source_name_collisions(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  from sods.core.hashing import sha256
  from sods.pkgs.origin import Origin
  from sods.pkgs.package import Package
  from sods.store.store import LocalStore

  cache = tmp_path / 'cache'
  sources = cache / 'sources'
  sources.mkdir(parents=True)
  (sources / 'SOURCES.json').write_text(
    '{"packages": [], "sources": []}\n', encoding='utf-8'
  )
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    for name, payload in (('first', b'one'), ('second', b'two')):
      path = tmp_path / f'{name}.tar.gz'
      path.write_bytes(payload)
      store.add_path_to_store('source', path, recursive=False)
      origin = Origin('source', sha256(payload), url=f'https://example.org/{name}')
      package = Package(name, '1', source=origin)
      tool._publish_package_sources(package, store, cache)

  data = json.loads((sources / 'SOURCES.json').read_text(encoding='utf-8'))
  entries = [item for item in data['sources'] if item.get('original_name') == 'source']
  assert len(entries) == 2
  assert len({item['filename'] for item in entries}) == 2
  assert all((sources / item['filename']).is_file() for item in entries)


def test_publish_package_sources_includes_dependency_sources(
  tmp_path: Path,
) -> None:
  tool = _load_tool()
  from sods.core.hashing import sha256
  from sods.pkgs.origin import Origin
  from sods.pkgs.package import Package
  from sods.store.store import LocalStore

  cache = tmp_path / 'cache'
  sources = cache / 'sources'
  sources.mkdir(parents=True)
  (sources / 'SOURCES.json').write_text(
    '{"packages": [], "sources": []}\n', encoding='utf-8'
  )
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    dep_path = tmp_path / 'dep-1.tar.gz'
    dep_path.write_bytes(b'dep')
    store.add_path_to_store('dep-1.tar.gz', dep_path, recursive=False)
    dep_origin = Origin('dep-1.tar.gz', sha256(b'dep'), url='https://example.org/dep')
    dependency = Package('dep', '1', source=dep_origin)

    root_path = tmp_path / 'root-1.tar.gz'
    root_path.write_bytes(b'root')
    store.add_path_to_store('root-1.tar.gz', root_path, recursive=False)
    root_origin = Origin(
      'root-1.tar.gz', sha256(b'root'), url='https://example.org/root'
    )
    root = Package('root', '1', source=root_origin, inputs=(dependency,))
    tool._publish_package_sources(root, store, cache)

  data = json.loads((sources / 'SOURCES.json').read_text(encoding='utf-8'))
  names = {item['name'] for item in data['sources']}
  assert {'root-1.tar.gz', 'dep-1.tar.gz'} <= names
  assert {'root-1', 'dep-1'} <= set(data['packages'])
