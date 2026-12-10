from __future__ import annotations

import shutil
import stat
from collections.abc import Iterator
from pathlib import Path

import pytest

from sods.core.hashing import sha256
from sods.core.storepath import StorePath, text_path
from sods.core.text import Text
from sods.store.errors import PathCollision, StoreError, UnknownReference
from sods.store.nar import dump_path, dump_string, remove_path
from sods.store.store import LocalStore


@pytest.fixture
def store(tmp_path: Path) -> Iterator[LocalStore]:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def test_add_text_registers_a_read_only_file(store: LocalStore, tmp_path: Path) -> None:
  path = store.add_text_to_store('hello.txt', b'hello')
  assert path == text_path('hello.txt', sha256(b'hello'), store_dir=store.store_dir)
  assert Path(path.path).read_bytes() == b'hello'
  assert stat.S_IMODE(Path(path.path).stat().st_mode) == 0o444
  assert store.is_valid_path(path)

  info = store.query_path_info(path)
  assert info is not None
  assert info.nar_hash == sha256(dump_string(b'hello'))
  assert info.nar_size == len(dump_string(b'hello'))
  assert info.references == frozenset()
  assert info.deriver is None
  assert info.ultimate is True

  assert store.add_text_to_store('hello.txt', b'hello') == path


def test_data_store_round_trips_nar_and_flat_data(
  store: LocalStore, tmp_path: Path
) -> None:
  source = tmp_path / 'source'
  (source / 'bin').mkdir(parents=True)
  (source / 'bin' / 'tool').write_text('tool', encoding='utf-8')
  nar = dump_path(source)
  path = store.add_nar_to_store('nar-source', nar)
  assert path == store.add_path_to_store('nar-source', source)
  assert (Path(path.path) / 'bin' / 'tool').read_text() == 'tool'
  assert store.verify() == ()

  data = store.add_data_to_store('flat-data', b'flat')
  assert Path(data.path).read_text() == 'flat'
  info = store.query_path_info(data)
  assert info is not None
  assert info.nar_size == len(dump_string(b'flat'))

  script = store.add_data_to_store('script', b'#!/bin/sh\n', executable=True)
  assert stat.S_IMODE(Path(script.path).stat().st_mode) == 0o555
  assert store.verify() == ()


def test_export_and_import_between_stores(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as source:
    dependency = source.add_text_to_store('dependency', b'dependency')
    dependent = source.add_text_to_store(
      'dependent', f'dep={dependency}', references=[dependency]
    )
    dependency_info = source.query_path_info(dependency)
    dependent_info = source.query_path_info(dependent)
    assert dependency_info is not None
    assert dependent_info is not None
    dependency_nar = source.export_nar(dependency)
    dependent_nar = source.export_nar(dependent)
    assert dependency_nar == dump_path(Path(dependency.path))
    missing = StorePath('0' * 32, 'missing', source.store_dir)
    with pytest.raises(StoreError, match='not valid'):
      source.export_nar(missing)
  remove_path(store_dir)

  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    imported = target.import_nar(
      dependency,
      dependency_nar,
      dependency_info.references,
      deriver=dependency_info.deriver,
    )
    assert imported.path == dependency
    dependent_imported = target.import_nar(
      dependent,
      dependent_nar,
      dependent_info.references,
      deriver=dependent_info.deriver,
    )
    assert dependent_imported.references == frozenset({dependency})
    assert Path(dependent.path).read_text() == f'dep={dependency}'
    assert target.verify() == ()
    assert (
      target.import_nar(dependent, dependent_nar, dependent_info.references)
      == dependent_imported
    )


def test_database_is_private(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite'):
    pass
  assert stat.S_IMODE((tmp_path / 'db.sqlite').stat().st_mode) == 0o600


def test_text_accepts_a_text_value_and_keeps_its_context(store: LocalStore) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  value = Text(f'dep={dependency}', frozenset({dependency}))
  path = store.add_text_to_store('dependent', value)
  assert store.references(path) == frozenset({dependency})
  assert store.closure([path]) == frozenset({path, dependency})


def test_references_and_referrers(store: LocalStore) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  dependent = store.add_text_to_store(
    'dependent', f'dep={dependency}', references=[dependency]
  )
  assert store.references(dependent) == frozenset({dependency})
  assert store.referrers(dependency) == frozenset({dependent})


def test_unknown_references_are_rejected(store: LocalStore) -> None:
  stranger = StorePath('f' * 32, 'stranger', store.store_dir)
  with pytest.raises(UnknownReference):
    store.add_text_to_store('text', b'text', references=[stranger])


def test_closure_rejects_invalid_roots(store: LocalStore) -> None:
  stranger = StorePath('f' * 32, 'stranger', store.store_dir)
  with pytest.raises(UnknownReference):
    store.closure([stranger])


def test_recursive_store_scans_references(store: LocalStore, tmp_path: Path) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  tree = tmp_path / 'tree'
  tree.mkdir()
  (tree / 'a.txt').write_text(f'dep={dependency}')
  (tree / 'sub').mkdir()
  (tree / 'sub' / 'b.txt').write_text('nothing')
  (tree / 'link').symlink_to('a.txt')
  executable = tree / 'run'
  executable.write_text('#!/bin/sh\n')
  executable.chmod(0o755)

  path = store.add_path_to_store('tree-1.0', tree)
  info = store.query_path_info(path)
  assert info is not None
  assert info.references == frozenset({dependency})
  assert store.closure([path]) == frozenset({path, dependency})
  assert (Path(path.path) / 'a.txt').read_text() == f'dep={dependency}'
  assert (Path(path.path) / 'link').is_symlink()
  assert stat.S_IMODE((Path(path.path) / 'sub').stat().st_mode) == 0o555
  assert stat.S_IMODE((Path(path.path) / 'run').stat().st_mode) == 0o555

  assert sha256(dump_path(Path(path.path))) == info.nar_hash
  assert store.verify() == ()
  assert store.add_path_to_store('tree-1.0', tree) == path


def test_recursive_paths_are_content_addressed(
  store: LocalStore, tmp_path: Path
) -> None:
  tree = tmp_path / 'tree'
  tree.mkdir()
  (tree / 'file').write_bytes(b'payload')
  first = store.add_path_to_store('payload', tree)

  copy = tmp_path / 'copy'
  shutil.copytree(tree, copy)
  assert store.add_path_to_store('payload', copy) == first


def test_flat_outputs_are_files_and_carry_no_references(
  store: LocalStore, tmp_path: Path
) -> None:
  source = tmp_path / 'data'
  source.write_bytes(b'flat payload')
  flat = store.add_path_to_store('data', source, recursive=False)
  recursive = store.add_path_to_store('data', source)
  assert flat != recursive
  info = store.query_path_info(flat)
  assert info is not None
  assert info.references == frozenset()

  with pytest.raises(ValueError):
    store.add_path_to_store('tree', tmp_path, recursive=False)


def test_verify_detects_tampering(store: LocalStore) -> None:
  path = store.add_text_to_store('tamper', b'good')
  assert store.verify() == ()
  target = Path(path.path)
  target.chmod(0o644)
  target.write_bytes(b'bad')
  issues = store.verify()
  assert any('NAR hash mismatch' in issue.message for issue in issues)


def test_gc_keeps_the_closure_of_roots(store: LocalStore) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  dependent = store.add_text_to_store(
    'dependent', f'dep={dependency}', references=[dependency]
  )
  assert store.collect_garbage([dependent]).removed == ()
  assert store.query_all_valid_paths() == frozenset({dependency, dependent})

  result = store.collect_garbage([], collect_all=True)
  assert set(result.removed) == {dependency, dependent}
  assert result.bytes_freed > 0
  assert store.query_all_valid_paths() == frozenset()
  assert not Path(dependency.path).exists()
  assert not Path(dependent.path).exists()


def test_gc_without_roots_is_refused(store: LocalStore) -> None:
  path = store.add_text_to_store('keep', b'keep')
  with pytest.raises(StoreError, match='no roots'):
    store.collect_garbage([])
  assert store.is_valid_path(path)
  with pytest.raises(StoreError, match='cannot be combined'):
    store.collect_garbage([path], collect_all=True)


def test_gc_removes_read_only_trees(store: LocalStore, tmp_path: Path) -> None:
  tree = tmp_path / 'tree'
  tree.mkdir()
  (tree / 'file').write_bytes(b'payload')
  path = store.add_path_to_store('tree', tree)
  store.collect_garbage([], collect_all=True)
  assert not Path(path.path).exists()


def test_database_is_bound_to_its_store(tmp_path: Path) -> None:
  db_path = tmp_path / 'db.sqlite'
  with LocalStore(str(tmp_path / 'storeA'), db_path) as store:
    path = store.add_text_to_store('bound', b'bound')
  with pytest.raises(StoreError, match='belongs to store'):
    LocalStore(str(tmp_path / 'storeB'), db_path)
  with LocalStore(str(tmp_path / 'storeA'), db_path) as reopened:
    assert reopened.is_valid_path(path)


def test_metadata_persists_across_reopen(store: LocalStore) -> None:
  path = store.add_text_to_store('persisted', b'persisted')
  db_path = store.db_path
  store.close()
  with LocalStore(store.store_dir, db_path) as reopened:
    info = reopened.query_path_info(path)
    assert info is not None
    assert info.nar_hash == sha256(dump_string(b'persisted'))


def test_unregistered_path_collision(store: LocalStore) -> None:
  data = b'collision'
  path = text_path('collision', sha256(data), store_dir=store.store_dir)
  Path(path.path).write_bytes(b'orphan')
  with pytest.raises(PathCollision):
    store.add_text_to_store('collision', data)


def test_query_all_valid_paths(store: LocalStore) -> None:
  first = store.add_text_to_store('first', b'first')
  second = store.add_text_to_store('second', b'second')
  assert store.query_all_valid_paths() == frozenset({first, second})
