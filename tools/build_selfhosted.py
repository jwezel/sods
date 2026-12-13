'''Build the stage-3 GCC and stage-4 glibc self-hosted toolchain.

The base closure is already seed-free; this helper builds the next layer:
stage-2 binutils against the seed-free glibc, a stage-3 sysroot, a stage-3
GCC compiled by stage-2 GCC, and a stage-4 glibc compiled by stage-3 GCC.

Pass ``--check`` to rebuild each output and compare it with the registered
NAR.  Pass ``--verify-closure`` to assert that neither the stage-3 compiler
nor the stage-4 glibc reaches a bootstrap/stage-2 node through references.
'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs.modern import binutils_stage2
from sods.pkgs.stage3 import gcc_stage3, glibc_stage4, stage3_sysroot
from sods.store.store import LocalStore

PACKAGES = (binutils_stage2, stage3_sysroot, gcc_stage3, glibc_stage4)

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
  '''Build the self-hosted toolchain and return output store paths.'''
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
      for package in (gcc_stage3, glibc_stage4):
        output = plan.graph.output_paths(plan.derivation(package))['out']
        closure = store.closure([output])
        seeds = sorted(
          str(path)
          for path in closure
          if path != output and any(marker in str(path) for marker in SEED_MARKERS)
        )
        print(
          f'{package.store_name}: closure={len(closure)} seed-nodes={len(seeds)}',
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
    help='reject bootstrap/stage-2 references in the stage-3/4 closures',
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
