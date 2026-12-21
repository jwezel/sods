'''Tests for publishing corresponding sources with the public cache.'''

from __future__ import annotations

import importlib.util
import json
import sys
from types import ModuleType
from pathlib import Path

from sods.core.hashing import sha256
from sods.pkgs.origin import Origin
from sods.pkgs.package import Package
from sods.store.store import LocalStore

ROOT = Path(__file__).parents[1]


def _load_tool(name: str) -> ModuleType:
  path = ROOT / 'tools' / f'{name}.py'
  spec = importlib.util.spec_from_file_location(name, path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules[name] = module
  spec.loader.exec_module(module)
  return module


def test_publish_sources_copies_origins_and_writes_a_manifest(
  tmp_path: Path, monkeypatch
) -> None:
  tool = _load_tool('publish_sources')
  data = b'demo source archive\n'
  source = tmp_path / 'demo-1.0.tar.gz'
  source.write_bytes(data)
  store_dir = tmp_path / 'store'
  cache_dir = tmp_path / 'cache'
  with LocalStore(str(store_dir), tmp_path / 'db.sqlite') as store:
    added = store.add_path_to_store('demo-1.0.tar.gz', source, recursive=False)
    origin = Origin('demo-1.0.tar.gz', sha256(data), url='https://example.org/demo')
    assert origin.store_path(store.store_dir) == added
    package = Package('demo', '1.0', source=origin)
    monkeypatch.setattr(tool, 'closure_packages', lambda: (package,))
    manifest = tool.publish_sources(store, cache_dir)

  assert manifest['packages'] == ['demo-1.0']
  assert len(manifest['sources']) == 1
  entry = manifest['sources'][0]
  assert entry['package'] == 'demo-1.0'
  assert entry['name'] == 'demo-1.0.tar.gz'
  assert entry['method'] == 'url-fetch'
  assert entry['urls'] == ['https://example.org/demo']
  assert entry['sha256'] == origin.sha256.render()
  assert entry['store_path'] == str(added)
  assert (cache_dir / 'sources' / 'demo-1.0.tar.gz').read_bytes() == data
  written = json.loads(
    (cache_dir / 'sources' / 'SOURCES.json').read_text(encoding='utf-8')
  )
  assert written == manifest


def test_publish_sources_replaces_stale_source_files(
  tmp_path: Path, monkeypatch
) -> None:
  tool = _load_tool('publish_sources')
  data = b'fresh\n'
  source = tmp_path / 'fresh-1.0.tar.gz'
  source.write_bytes(data)
  cache_dir = tmp_path / 'cache'
  stale = cache_dir / 'sources' / 'stale.tar.gz'
  stale.parent.mkdir(parents=True)
  stale.write_bytes(b'stale')
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    store.add_path_to_store('fresh-1.0.tar.gz', source, recursive=False)
    origin = Origin('fresh-1.0.tar.gz', sha256(data), url='https://example.org/f')
    package = Package('fresh', '1.0', source=origin)
    monkeypatch.setattr(tool, 'closure_packages', lambda: (package,))
    tool.publish_sources(store, cache_dir)

  assert not stale.exists()
  assert (cache_dir / 'sources' / 'fresh-1.0.tar.gz').read_bytes() == data
