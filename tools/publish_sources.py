'''Publish corresponding source archives for the stage-4 base closure.

Copies each source origin of the ``stage4-base`` packages and the stage-4
glibc from the store into ``<cache-dir>/sources`` and writes a
``sources/SOURCES.json`` manifest with hashes, upstream URLs, and local
repository paths.
'''

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from sods.pkgs import BASE_SETS
from sods.pkgs.package import Package
from sods.pkgs.stage3 import glibc_stage4
from sods.store.store import LocalStore, Store


def closure_packages() -> tuple[Package, ...]:
  '''Return the packages whose binaries the public cache distributes.'''
  return tuple(package for _, package in BASE_SETS['stage4-base']) + (glibc_stage4,)


def publish_sources(store: Store, cache_dir: Path) -> dict[str, object]:
  '''Copy closure sources into ``cache_dir/sources`` and write the manifest.'''
  cache_dir = Path(cache_dir)
  sources_dir = cache_dir / 'sources'
  if sources_dir.exists():
    shutil.rmtree(sources_dir)
  sources_dir.mkdir(parents=True)

  packages = closure_packages()
  seen: dict[str, str] = {}
  entries: list[dict[str, object]] = []
  for package in packages:
    origins = ([package.source] if package.source is not None else []) + list(
      package.sources
    )
    for origin in origins:
      store_path = origin.store_path(store.store_dir)
      digest = origin.sha256.render()
      if origin.name in seen:
        if seen[origin.name] != digest:
          raise ValueError(
            f'source name collision: {origin.name} has conflicting hashes'
          )
        continue
      seen[origin.name] = digest
      source = Path(store_path.path)
      if not source.exists():
        raise FileNotFoundError(f'source is missing from the store: {store_path}')
      target = sources_dir / origin.name
      if source.is_dir():
        shutil.copytree(source, target)
      else:
        shutil.copy2(source, target)
      entries.append(
        {
          'package': package.store_name,
          'name': origin.name,
          'filename': origin.name,
          'method': origin.method,
          'sha256': digest,
          'urls': list(origin.endpoints()),
          'local_path': str(origin.path) if origin.path is not None else None,
          'store_path': str(store_path),
        }
      )

  manifest: dict[str, object] = {
    'packages': [package.store_name for package in packages],
    'sources': entries,
  }
  (sources_dir / 'SOURCES.json').write_text(
    json.dumps(manifest, indent=2) + '\n', encoding='utf-8'
  )
  return manifest


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--store-dir', required=True, type=Path)
  parser.add_argument('--db', required=True, type=Path)
  parser.add_argument('--cache-dir', required=True, type=Path)
  arguments = parser.parse_args(argv)
  store = LocalStore(str(arguments.store_dir), arguments.db)
  try:
    manifest = publish_sources(store, arguments.cache_dir)
  except (OSError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  finally:
    store.close()
  entries = manifest['sources']
  assert isinstance(entries, list)
  print(f'published {len(entries)} sources into {arguments.cache_dir / "sources"}')
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
