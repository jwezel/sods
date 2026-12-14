'''Verify a store path substituted from a binary cache.'''

from __future__ import annotations

import argparse
from pathlib import Path

from sods.core.storepath import StorePath
from sods.store.store import LocalStore


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--store-dir', required=True, type=Path)
  parser.add_argument('--db', required=True, type=Path)
  parser.add_argument('--output', required=True)
  arguments = parser.parse_args(argv)
  store = LocalStore(str(arguments.store_dir), arguments.db)
  try:
    info = store.query_path_info(StorePath.parse(arguments.output, store.store_dir))
    if info is None:
      raise SystemExit(f'path is not registered: {arguments.output}')
    print(
      'references:',
      [path.basename for path in sorted(info.references, key=str)],
    )
    issues = store.verify()
    if issues:
      raise SystemExit(f'store verification failed: {issues}')
    print('verify: ok')
  finally:
    store.close()
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
