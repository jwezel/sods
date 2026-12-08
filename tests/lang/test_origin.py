from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from sods.core.hashing import sha256
from sods.lang.plan import ensure_origin
from sods.pkgs.errors import OriginError
from sods.pkgs.origin import origin
from sods.store.nar import dump_path
from sods.store.store import LocalStore


@pytest.fixture
def store(tmp_path: Path) -> Iterator[LocalStore]:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def test_origin_hash_mismatch_is_an_origin_error(
  store: LocalStore, tmp_path: Path
) -> None:
  source = tmp_path / 'payload'
  source.write_bytes(b'payload')
  value = origin(
    'bad-hash-1.0',
    sha256(b'other'),
    method='local',
    path=source,
  )
  with pytest.raises(OriginError, match='hash mismatch'):
    ensure_origin(store, value)


def test_missing_local_source_is_an_origin_error(
  store: LocalStore, tmp_path: Path
) -> None:
  value = origin(
    'missing-source-1.0',
    sha256(b'x'),
    method='local',
    path=tmp_path / 'missing',
  )
  with pytest.raises(OriginError, match='cannot read source'):
    ensure_origin(store, value)


def test_origin_fetch_failure_is_an_origin_error(store: LocalStore) -> None:
  value = origin(
    'bad-url-1.0',
    sha256(b'x'),
    url='file:///definitely/not/here',
  )
  with pytest.raises(OriginError, match='cannot fetch'):
    ensure_origin(store, value)


@pytest.mark.skipif(shutil.which('git') is None, reason='git is required')
def test_origin_git_failure_is_an_origin_error(store: LocalStore) -> None:
  value = origin(
    'bad-git-1.0',
    sha256(b'x'),
    url='file:///definitely/not/here',
    method='git-fetch',
    recursive=True,
    directory=True,
  )
  with pytest.raises(OriginError, match='git clone failed'):
    ensure_origin(store, value)


def test_recursive_origin_with_references_fails_cleanly(
  store: LocalStore, tmp_path: Path
) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  source = tmp_path / 'source'
  source.mkdir()
  (source / 'file').write_text(str(dependency))
  value = origin(
    'ref-source-1.0',
    sha256(dump_path(source)),
    method='local',
    path=source,
    recursive=True,
    directory=True,
  )
  with pytest.raises(OriginError, match='cannot add source'):
    ensure_origin(store, value)
