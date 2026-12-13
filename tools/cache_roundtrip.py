'''Publish a signed binary cache and consume it over HTTP.

``publish`` creates a small store, adds two dependent paths to a signed
cache, and writes the public key and path list under ``WORK/publish``.  A CI
job can upload that directory as an artifact.

``consume`` is run in a fresh job with the same ``WORK`` path but without the
store.  It serves the cache over localhost HTTP, substitutes both paths into
an empty store, and verifies signatures, references, contents, and the store.

``roundtrip`` runs both phases locally, deleting the publisher store before
consuming.
'''

from __future__ import annotations

import argparse
import json
import secrets
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from sods.core.storepath import StorePath
from sods.store.nar import remove_path
from sods.store.store import LocalStore
from sods.subst.cache import LocalBinaryCache, Substituter
from sods.subst.ed25519 import PublicKey, SigningKey

KEY_NAME = 'sods-roundtrip'
DEPENDENCY_CONTENT = b'signed-cache-dependency\n'


def _layout(work: Path) -> tuple[Path, Path, Path, Path, Path]:
  store_dir = work / 'store'
  db = work / 'store.sqlite'
  secret = work / 'secret.key'
  publish = work / 'publish'
  return store_dir, db, secret, publish, publish / 'cache'


def publish(work: Path) -> None:
  '''Create a signed cache and publishable metadata under ``work/publish``.'''
  if work.exists():
    remove_path(work)
  work.mkdir(parents=True)
  store_dir, db, secret, publish, _cache_dir = _layout(work)
  publishing = publish / 'cache'
  publishing.parent.mkdir(parents=True, exist_ok=True)

  key = SigningKey(secrets.token_bytes(32))
  cache = LocalBinaryCache(publishing, signing_key=key, key_name=KEY_NAME)
  with LocalStore(str(store_dir), db) as store:
    dependency = store.add_text_to_store('cache-dependency', DEPENDENCY_CONTENT)
    dependent = store.add_text_to_store(
      'cache-dependent',
      f'dependency={dependency}\n'.encode(),
      references=[dependency],
    )
    cache.add(store, dependency)
    cache.add(store, dependent)

  payload = {
    'store_dir': str(store_dir),
    'dependency': str(dependency),
    'dependent': str(dependent),
  }
  (publish / 'paths.json').write_text(json.dumps(payload, indent=2) + '\n')
  (publish / 'public.key').write_bytes(key.public_key.data)
  secret.write_bytes(key.seed)
  print(f'published signed cache: {publishing}')
  print(f'dependency: {dependency}')
  print(f'dependent:  {dependent}')


def consume(work: Path) -> None:
  '''Substitute the published cache into a fresh store over HTTP.'''
  store_dir, db, _secret, publish, cache_dir = _layout(work)
  public_file = publish / 'public.key'
  paths_file = publish / 'paths.json'
  if not cache_dir.is_dir() or not public_file.is_file() or not paths_file.is_file():
    raise SystemExit(f'missing published cache under {publish}')
  if store_dir.exists() or db.exists():
    raise SystemExit(f'target store already exists: {store_dir}')

  payload = json.loads(paths_file.read_text())
  if Path(payload['store_dir']) != store_dir:
    raise SystemExit(
      f'store directory mismatch: published {payload["store_dir"]}, target {store_dir}'
    )
  key = PublicKey(public_file.read_bytes())

  handler = partial(SimpleHTTPRequestHandler, directory=str(cache_dir))
  server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
  thread = Thread(target=server.serve_forever, daemon=True)
  thread.start()
  try:
    port = server.server_address[1]
    base = f'http://127.0.0.1:{port}/'
    with LocalStore(str(store_dir), db) as target:
      substituter = Substituter(target, (base,), keys={KEY_NAME: key})
      dependency = substituter.fetch(
        StorePath.parse(payload['dependency'], target.store_dir)
      )
      fetched = substituter.fetch(
        StorePath.parse(payload['dependent'], target.store_dir)
      )
      assert fetched.references == frozenset({dependency.path})
      text = Path(fetched.path.path).read_text()
      if text != f'dependency={dependency.path}\n':
        raise SystemExit('dependent content does not match its reference')
      if Path(dependency.path.path).read_text() != DEPENDENCY_CONTENT.decode():
        raise SystemExit('dependency content mismatch')
      issues = target.verify()
      if issues:
        raise SystemExit(f'store verification failed: {issues}')
      print(f'consumed signed cache over HTTP: {base}')
      print(f'dependency: {dependency.path}')
      print(f'dependent:  {fetched.path}')
      print('store verify: ok')
  finally:
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()


def roundtrip(work: Path) -> None:
  '''Publish, remove the publisher store, then consume.'''
  publish(work)
  store_dir, db, _secret, _publish, _cache = _layout(work)
  if store_dir.exists():
    remove_path(store_dir)
  if db.exists():
    db.unlink()
  consume(work)


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('command', choices=('publish', 'consume', 'roundtrip'))
  parser.add_argument(
    '--work-dir', required=True, type=Path, help='directory for store and cache'
  )
  arguments = parser.parse_args(argv)
  arguments.work_dir = arguments.work_dir.resolve()
  if arguments.command == 'publish':
    publish(arguments.work_dir)
  elif arguments.command == 'consume':
    consume(arguments.work_dir)
  else:
    roundtrip(arguments.work_dir)
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
