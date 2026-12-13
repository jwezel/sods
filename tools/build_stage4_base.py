'''Build the base package set with stage-3 GCC and stage-4 glibc.

This is the adoption path for stage-4 glibc: the same pure recipes as the
stage-2 base, but compiled by ``cc-stage4`` against ``glibc-2.41-stage4``.
Pass ``--check`` to rebuild and compare each registered NAR, and
``--verify-closure`` to reject bootstrap/stage-2 nodes in the runtime
closure.
'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs.base4 import (
  bash_stage4,
  coreutils_stage4,
  gawk_stage4,
  grep_stage4,
  gzip_stage4,
  openssl_stage4,
  perl_stage4,
  pkgconf_stage4,
  python_stage4,
  sed_stage4,
  tar_stage4,
  xz_stage4,
  zstd_stage4,
)
from sods.store.store import LocalStore

PACKAGES = (
  bash_stage4,
  coreutils_stage4,
  gawk_stage4,
  grep_stage4,
  gzip_stage4,
  openssl_stage4,
  perl_stage4,
  pkgconf_stage4,
  python_stage4,
  sed_stage4,
  tar_stage4,
  xz_stage4,
  zstd_stage4,
)

SEED_MARKERS = (
  'bootstrap-',
  'gcc-5.5.0',
  'gcc-4.8.2',
  'gcc-4.9.4',
  'gcc-7.5.0',
  'gcc-10.5.0',
  'modern-sysroot',
  'cc-glibc',
  'cc-stage2',
  'stage2-sysroot',
  'binutils-2.42',
)


def build(
  *,
  store_dir: Path,
  db: Path,
  log_dir: Path,
  check: bool,
  verify_closure: bool,
) -> dict[str, str]:
  '''Build the stage-4 base set and return its output paths.'''
  log_dir.mkdir(parents=True, exist_ok=True)
  store = LocalStore(str(store_dir), db)
  try:
    plan = PackagePlan(store)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=log_dir)
    outputs: dict[str, str] = {}
    for package in PACKAGES:
      drv = plan.derivation(package)
      result = engine.build(drv)
      outputs[package.store_name] = result.outputs['out'].path
      print(f'built {package.store_name}: {result.outputs["out"].path}', flush=True)
    if check:
      for package in PACKAGES:
        engine.build(plan.derivation(package), check=True)
        print(f'reproducible {package.store_name}', flush=True)
    if verify_closure:
      own = {
        plan.graph.output_paths(plan.derivation(package))['out'] for package in PACKAGES
      }
      closure: set = set()
      for path in own:
        closure |= set(store.closure([path]))
      seeds = sorted(
        str(path)
        for path in closure
        if path not in own and any(marker in str(path) for marker in SEED_MARKERS)
      )
      print(
        f'stage-4 base closure: {len(closure)} nodes, {len(seeds)} seed nodes',
        flush=True,
      )
      for seed in seeds:
        print(f'  seed: {seed}', flush=True)
      if seeds:
        raise SystemExit(1)
    return outputs
  finally:
    store.close()


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--store-dir', required=True, type=Path)
  parser.add_argument('--db', required=True, type=Path)
  parser.add_argument('--log-dir', required=True, type=Path)
  parser.add_argument(
    '--check', action='store_true', help='rebuild and compare registered outputs'
  )
  parser.add_argument(
    '--verify-closure',
    action='store_true',
    help='reject bootstrap/stage-2 references in the base closure',
  )
  arguments = parser.parse_args(argv)
  outputs = build(
    store_dir=arguments.store_dir,
    db=arguments.db,
    log_dir=arguments.log_dir,
    check=arguments.check,
    verify_closure=arguments.verify_closure,
  )
  for name, path in outputs.items():
    print(f'{name}\t{path}')
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
