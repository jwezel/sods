from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.core.storepath import StorePath
from sods.profile.errors import ProfileError
from sods.profile.manifest import Manifest, ManifestEntry
from sods.core.values import Map
from sods.profile.profile import ProfileManager, create_generation
from sods.store.store import LocalStore


@pytest.fixture
def store(tmp_path: Path):
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def test_manifest_json_round_trip(store: LocalStore) -> None:
  output = store.add_text_to_store('output', b'payload')
  manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))
  restored = Manifest.from_json(manifest.to_json())
  assert restored == manifest
  assert restored.names() == ('demo',)
  assert restored.get('demo') is not None
  assert restored.get('missing') is None
  assert restored.remove('demo').entries == ()
  assert restored.add(
    ManifestEntry('other', '2.0', Map([('out', str(output))]))
  ).names() == (
    'demo',
    'other',
  )


def test_manifest_rejects_bad_data() -> None:
  with pytest.raises(ProfileError):
    Manifest.from_json('not json')
  with pytest.raises(ProfileError):
    Manifest.from_json('{"version": 2, "packages": []}')
  with pytest.raises(ProfileError):
    ManifestEntry('demo', '1.0', Map([('out', 'relative/path')]))
  with pytest.raises(ProfileError):
    ManifestEntry('demo', '1.0', Map())


def test_profile_generations_and_rollback(store: LocalStore, tmp_path: Path) -> None:
  source = tmp_path / 'pkg'
  (source / 'bin').mkdir(parents=True)
  (source / 'bin' / 'tool').write_text('tool')
  output = store.add_path_to_store('demo-1.0', source, recursive=True)
  manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))

  manager = ProfileManager(
    'test',
    state_dir=tmp_path / 'state',
    store_dir=store.store_dir,
  )
  first = create_generation(manager, store, manifest)
  assert manager.current() == first
  assert first[0] == 1
  profile = Path(first[2].path)
  assert (profile / 'manifest.json').exists()
  link = profile / 'bin' / 'tool'
  assert link.is_symlink()
  assert link.resolve() == (Path(output.path) / 'bin' / 'tool').resolve()
  assert manager.current_manifest() == manifest
  assert manager.roots() == frozenset({first[2]})

  second = create_generation(manager, store, manifest)
  assert second[0] == 2
  assert manager.current() == second
  rolled = manager.rollback()
  assert rolled == first
  assert manager.current() == first


def test_gc_roots_use_the_managers_state_directory(
  store: LocalStore, tmp_path: Path, monkeypatch
) -> None:
  root = store.add_text_to_store('gc-root', b'gc-root')
  gcroots = tmp_path / 'state' / 'gcroots'
  gcroots.mkdir(parents=True)
  (gcroots / 'root').symlink_to(root.path)
  monkeypatch.chdir(tmp_path)
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  assert manager.gc_roots() == frozenset({root})


def test_profile_rollback_without_previous_fails(
  store: LocalStore, tmp_path: Path
) -> None:
  manager = ProfileManager(
    'empty',
    state_dir=tmp_path / 'state',
    store_dir=store.store_dir,
  )
  with pytest.raises(ProfileError):
    manager.rollback()


def test_profile_name_and_missing_output_validation(
  store: LocalStore, tmp_path: Path
) -> None:
  with pytest.raises(ProfileError):
    ProfileManager('bad/name', state_dir=tmp_path / 'state')
  missing = Manifest(
    (
      ManifestEntry(
        'missing',
        '1.0',
        Map([('out', str(StorePath('0' * 32, 'missing', store.store_dir)))]),
      ),
    )
  )
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  with pytest.raises(ProfileError, match='missing'):
    create_generation(manager, store, missing)
