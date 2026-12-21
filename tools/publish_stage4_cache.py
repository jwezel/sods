'''Publish real stage-4 package closures as a signed xz binary cache.

Builds the requested packages if needed, adds every path in their runtime
closures with xz compression, and writes ``public.key``,
``trusted-public-keys``, and ``paths.json``.
Use ``--base-set`` to publish the whole ``stage4-base`` set, and
``--secret-key`` to sign with a persistent key created by
``sods cache keygen``.
'''

from __future__ import annotations

import argparse
import base64
import json
import secrets
from pathlib import Path

from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import BASE_SETS, STAGE4_REGISTRY, Package, package_by_name
from sods.store.store import LocalStore
from sods.subst.cache import LocalBinaryCache
from sods.subst.ed25519 import SigningKey


def _load_key(path: Path | None) -> SigningKey:
  if path is None:
    return SigningKey(secrets.token_bytes(32))
  try:
    seed = bytes.fromhex(path.read_text(encoding='utf-8').strip())
  except ValueError as error:
    raise SystemExit(f'invalid secret key {path}: {error}') from error
  if len(seed) != 32:
    raise SystemExit(f'invalid secret key length in {path}')
  return SigningKey(seed)


def trusted_public_key(key_name: str, key: SigningKey) -> str:
  '''Return the client-format ``name:base64`` public key line.'''
  encoded = base64.b64encode(key.public_key.data).decode('ascii')
  return f'{key_name}:{encoded}\n'


def _packages(
  package_names: list[str] | None, base_set: bool
) -> list[tuple[str, Package]]:
  if base_set:
    group = BASE_SETS.get('stage4-base')
    if group is None:
      raise SystemExit('stage4-base is not registered')
    return list(group)
  names = package_names or ['coreutils-stage4']
  result: list[tuple[str, Package]] = []
  for name in names:
    package = STAGE4_REGISTRY.get(name) or package_by_name(name)
    result.append((name, package))
  return result


def publish(
  *,
  store_dir: Path,
  db: Path,
  cache_dir: Path,
  log_dir: Path,
  package_names: list[str] | None,
  base_set: bool,
  key_name: str,
  secret_key: Path | None,
) -> dict[str, object]:
  selected = _packages(package_names, base_set)
  cache_dir.mkdir(parents=True, exist_ok=True)
  log_dir.mkdir(parents=True, exist_ok=True)
  store = LocalStore(str(store_dir), db)
  try:
    plan = PackagePlan(store)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=log_dir)
    outputs: dict[str, str] = {}
    roots = []
    for name, package in selected:
      derivation = plan.derivation(package)
      engine.build(derivation)
      package_outputs = plan.graph.output_paths(derivation)
      outputs[name] = str(package_outputs['out'])
      roots.extend(package_outputs.values())
    closure = sorted(store.closure(roots), key=str)
    key = _load_key(secret_key)
    cache = LocalBinaryCache(cache_dir, signing_key=key, key_name=key_name)
    for path in closure:
      cache.add(store, path, compression='xz')
  finally:
    store.close()

  (cache_dir / 'public.key').write_bytes(key.public_key.data)
  (cache_dir / 'trusted-public-keys').write_text(
    trusted_public_key(key_name, key), encoding='utf-8'
  )
  first_output = next(iter(outputs.values()))
  payload: dict[str, object] = {
    'packages': [name for name, _package in selected],
    'key_name': key_name,
    'output': first_output,
    'outputs': outputs,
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
  parser.add_argument('--package', action='append', default=None)
  parser.add_argument('--base-set', action='store_true')
  parser.add_argument('--key-name', default='sods-stage4')
  parser.add_argument('--secret-key', type=Path, default=None)
  arguments = parser.parse_args(argv)
  payload = publish(
    store_dir=arguments.store_dir,
    db=arguments.db,
    cache_dir=arguments.cache_dir,
    log_dir=arguments.log_dir,
    package_names=arguments.package,
    base_set=arguments.base_set,
    key_name=arguments.key_name,
    secret_key=arguments.secret_key,
  )
  print(json.dumps(payload, indent=2))
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
