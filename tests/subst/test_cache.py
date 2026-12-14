from __future__ import annotations

from pathlib import Path

import pytest

from sods.core.storepath import StorePath
from sods.subst.cache import LocalBinaryCache, Substituter
from sods.subst.ed25519 import SigningKey
from sods.subst.errors import SignatureError, SubstituteError
from sods.store.nar import remove_path
from sods.store.store import LocalStore


def test_cache_round_trip_with_references(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  key = SigningKey(b'\x04' * 32)

  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    dependency = store.add_text_to_store('dependency', b'dependency')
    path = store.add_text_to_store(
      'dependent', f'dep={dependency}', references=[dependency]
    )
    cache = LocalBinaryCache(cache_root, signing_key=key, key_name='test-cache')
    cache.add(store, dependency)
    cache.add(store, path)
  remove_path(store_dir)

  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(
      target,
      (cache_root.as_uri(),),
      keys={'test-cache': key.public_key},
    )
    dependency = substituter.fetch(dependency)
    fetched = substituter.fetch(path)
    assert fetched.references == frozenset({dependency.path})
    assert (Path(fetched.path.path)).read_text() == f'dep={dependency.path}'
    assert target.verify() == ()


def test_references_are_fetched_recursively(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    dependency = store.add_text_to_store('dependency', b'dependency')
    dependent = store.add_text_to_store(
      'dependent', f'dep={dependency}', references=[dependency]
    )
    cache = LocalBinaryCache(cache_root)
    cache.add(store, dependency)
    cache.add(store, dependent)
  remove_path(store_dir)

  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(target, (cache_root.as_uri(),), allow_unsigned=True)
    fetched = substituter.fetch(dependent)
    assert target.is_valid_path(dependency)
    assert fetched.references == frozenset({dependency})
    assert target.verify() == ()


def test_unsigned_cache_is_rejected_when_keys_are_required(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('plain', b'plain')
    LocalBinaryCache(cache_root).add(store, path)
  remove_path(store_dir)
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(
      target,
      (cache_root.as_uri(),),
      keys={'test-cache': SigningKey(b'\x05' * 32).public_key},
    )
    with pytest.raises(SignatureError):
      substituter.fetch(path)


def test_unsigned_cache_without_keys_is_rejected(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('unsigned', b'unsigned')
    LocalBinaryCache(cache_root).add(store, path)
  remove_path(store_dir)
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(target, (cache_root.as_uri(),))
    with pytest.raises(SignatureError):
      substituter.fetch(path)


def test_unsigned_cache_can_be_allowed_explicitly(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('unsigned-ok', b'unsigned-ok')
    LocalBinaryCache(cache_root).add(store, path)
  remove_path(store_dir)
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(target, (cache_root.as_uri(),), allow_unsigned=True)
    info = substituter.fetch(path)
    assert info.path == path


def test_tampered_narinfo_is_rejected(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  key = SigningKey(b'\x06' * 32)
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('signed', b'signed')
    cache = LocalBinaryCache(cache_root, signing_key=key, key_name='test-cache')
    cache.add(store, path)
    narinfo_path = cache_root / f'{path.hash_part}.narinfo'
    narinfo_path.write_text(
      narinfo_path.read_text(encoding='utf-8').replace('NarSize: ', 'NarSize: 999'),
      encoding='utf-8',
    )
  remove_path(store_dir)
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(
      target,
      (cache_root.as_uri(),),
      keys={'test-cache': key.public_key},
    )
    with pytest.raises((SignatureError, SubstituteError)):
      substituter.fetch(path)


def test_missing_substitute_reports_an_error(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(target, ((tmp_path / 'empty-cache').as_uri(),))
    with pytest.raises(SubstituteError):
      substituter.fetch(StorePath('0' * 32, 'missing', target.store_dir))


def test_signed_cache_over_http(tmp_path: Path) -> None:
  from functools import partial
  from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
  from threading import Thread

  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  key = SigningKey(b'\x07' * 32)
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('remote-signed', b'remote-signed')
    cache = LocalBinaryCache(cache_root, signing_key=key, key_name='test-cache')
    cache.add(store, path)
  remove_path(store_dir)

  handler = partial(SimpleHTTPRequestHandler, directory=str(cache_root))
  server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
  thread = Thread(target=server.serve_forever, daemon=True)
  thread.start()
  try:
    port = server.server_address[1]
    with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
      substituter = Substituter(
        target,
        (f'http://127.0.0.1:{port}/',),
        keys={'test-cache': key.public_key},
      )
      info = substituter.fetch(path)
      assert info.path == path
      assert Path(info.path.path).read_text() == 'remote-signed'
      assert target.verify() == ()
  finally:
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()


def test_xz_compressed_cache_round_trip(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  key = SigningKey(b'\x08' * 32)
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('xz-compressed', b'xz-compressed')
    cache = LocalBinaryCache(cache_root, signing_key=key, key_name='xz-cache')
    cache.add(store, path, compression='xz')
    assert (cache_root / 'nar').glob('*.nar.xz')
  remove_path(store_dir)
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    substituter = Substituter(
      target, (cache_root.as_uri(),), keys={'xz-cache': key.public_key}
    )
    info = substituter.fetch(path)
    assert Path(info.path.path).read_text() == 'xz-compressed'
    assert target.verify() == ()


def test_substitute_drops_a_deriver_missing_from_the_target(tmp_path: Path) -> None:
  from dataclasses import replace

  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  key = SigningKey(b'\x09' * 32)
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as store:
    path = store.add_text_to_store('derived', b'derived')
    cache = LocalBinaryCache(cache_root, signing_key=key, key_name='deriver-cache')
    narinfo = cache.add(store, path)
    missing = StorePath('0' * 32, 'missing.drv', store.store_dir)
    (cache_root / f'{path.hash_part}.narinfo').write_text(
      replace(narinfo, deriver=missing).render(), encoding='utf-8'
    )
  remove_path(store_dir)
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    fetched = Substituter(
      target, (cache_root.as_uri(),), keys={'deriver-cache': key.public_key}
    ).fetch(path)
    assert fetched.deriver is None
    assert target.verify() == ()
