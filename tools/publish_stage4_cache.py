'''Publish one real stage-4 package closure as a signed xz binary cache.

The package is built if needed, every path in its runtime closure is added
with xz compression, and ``public.key``/``paths.json`` are written for a
consumer.  CI uploads the cache to the long-lived ``signed-cache`` branch.
'''

from __future__ import annotations

import argparse
import json
import secrets
from pathlib import Path

from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import STAGE4_REGISTRY, package_by_name
from sods.store.store import LocalStore
from sods.subst.cache import LocalBinaryCache
from sods.subst.ed25519 import SigningKey


def publish(
  *,
  store_dir: Path,
  db: Path,
  cache_dir: Path,
  log_dir: Path,
  package_name: str,
  key_name: str,
) -> dict[str, object]:
  package = STAGE4_REGISTRY.get(package_name) or package_by_name(package_name)
  cache_dir.mkdir(parents=True, exist_ok=True)
  log_dir.mkdir(parents=True, exist_ok=True)
  store = LocalStore(str(store_dir), db)
  try:
    plan = PackagePlan(store)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=log_dir)
    derivation = plan.derivation(package)
    engine.build(derivation)
    output = plan.graph.output_paths(derivation)['out']
    closure = sorted(store.closure([output]), key=str)
    key = SigningKey(secrets.token_bytes(32))
    cache = LocalBinaryCache(cache_dir, signing_key=key, key_name=key_name)
    for path in closure:
      cache.add(store, path, compression='xz')
  finally:
    store.close()

  (cache_dir / 'public.key').write_bytes(key.public_key.data)
  payload: dict[str, object] = {
    'package': package_name,
    'key_name': key_name,
    'output': str(output),
    'closure': [str(path) for path in closure],
  }
  (cache_dir / 'paths.json').write_text(json.dumps(payload, indent=2) + '\n')
  return payload


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--store-dir', required=True, type=Path)
  parser.add_argument('--db', required=True, type=Path)
  parser.add_argument('--cache-dir', required=True, type=Path)
  parser.add_argument('--log-dir', required=True, type=Path)
  parser.add_argument('--package', default='coreutils-stage4')
  parser.add_argument('--key-name', default='sods-stage4')
  arguments = parser.parse_args(argv)
  payload = publish(
    store_dir=arguments.store_dir,
    db=arguments.db,
    cache_dir=arguments.cache_dir,
    log_dir=arguments.log_dir,
    package_name=arguments.package,
    key_name=arguments.key_name,
  )
  print(json.dumps(payload, indent=2))
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
