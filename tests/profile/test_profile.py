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


def test_generations_infer_the_store_directory(
  store: LocalStore, tmp_path: Path
) -> None:
  path = store.add_text_to_store('one', b'one')
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  generation = manager.add_generation(path)
  other = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir='/some/other/store'
  )
  assert other.generations() == (generation,)
  assert other.current() == generation


def test_generation_rejects_a_different_store(tmp_path: Path) -> None:
  with (
    LocalStore(str(tmp_path / 'a'), tmp_path / 'a.sqlite') as first,
    LocalStore(str(tmp_path / 'b'), tmp_path / 'b.sqlite') as second,
  ):
    manager = ProfileManager(
      'test', state_dir=tmp_path / 'state', store_dir=first.store_dir
    )
    manager.add_generation(first.add_text_to_store('one', b'one'))
    with pytest.raises(ProfileError, match='uses store'):
      manager.add_generation(second.add_text_to_store('two', b'two'))


def test_profile_file_directory_collision_keeps_the_first(
  store: LocalStore, tmp_path: Path
) -> None:
  first = tmp_path / 'first'
  first.mkdir()
  (first / 'share').write_text('first')
  second = tmp_path / 'second'
  (second / 'share').mkdir(parents=True)
  (second / 'share' / 'doc').write_text('second')
  first_output = store.add_path_to_store('first-1.0', first)
  second_output = store.add_path_to_store('second-1.0', second)
  manifest = Manifest(
    (
      ManifestEntry('first', '1.0', Map([('out', str(first_output))])),
      ManifestEntry('second', '1.0', Map([('out', str(second_output))])),
    )
  )
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  generation = create_generation(manager, store, manifest)
  profile = Path(generation[2].path)
  assert (profile / 'share').is_symlink()
  assert (profile / 'share').read_text() == 'first'
  assert not (profile / 'share' / 'doc').exists()


def test_corrupt_generation_links_report_the_link(
  store: LocalStore, tmp_path: Path
) -> None:
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  (manager.profiles_dir / 'test-1-link').symlink_to('not-a-store-path')
  with pytest.raises(ProfileError, match='test-1-link'):
    manager.generations()

  (manager.profiles_dir / 'test-1-link').unlink()
  (manager.profiles_dir / 'test-1-link').mkdir()
  with pytest.raises(ProfileError, match='cannot read generation link'):
    manager.generations()
