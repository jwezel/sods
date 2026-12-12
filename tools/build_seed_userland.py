'''Build a boot userland linked against the source-built bootstrap glibc.

The converted packages in ``sods.pkgs`` use the host toolchain, so their
binaries need the host glibc and a modern x86-64 ISA.  This helper plans the
same recipes with the seed GCC, whose sysroot contains the source-built
bootstrap glibc, and exposes the seed store to the build sandbox.  The result
is a bash/sed/grep/tar set that a boot image can carry without host libc.

Coreutils is deliberately absent: coreutils 9.1's gnulib does not compile
against the bootstrap glibc's 2013 headers.  Grep and tar build fine but their
upstream suites assume a newer glibc, so their checks are skipped here.
'''

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sods.core.text import Text
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import PACKAGES
from sods.pkgs.package import Package
from sods.store.store import LocalStore


def _seed_userland_packages() -> dict[str, Package]:
  grep = PACKAGES['grep'].override(
    configure_flags=(
      *PACKAGES['grep'].configure_flags,
      Text('--disable-perl-regexp'),
    ),
    phases=PACKAGES['grep'].effective_phases.skip('check'),
  )
  tar = PACKAGES['tar'].override(phases=PACKAGES['tar'].effective_phases.skip('check'))
  return {
    'ncurses': PACKAGES['ncurses'],
    'readline': PACKAGES['readline'],
    'bash': PACKAGES['bash'],
    'sed': PACKAGES['sed'],
    'grep': grep,
    'tar': tar,
  }


def build_seed_userland(
  *,
  cc: Path,
  store_dir: Path,
  db: Path,
  log_dir: Path,
  seed_store: Path | None = None,
) -> dict[str, dict[str, str]]:
  '''Build the seed-linked userland and return the package output paths.'''
  seed_store = seed_store if seed_store is not None else cc.parents[2]
  store = LocalStore(str(store_dir), db)
  try:
    plan = PackagePlan(store, cc=str(cc))
    engine = BuildEngine(
      store,
      plan.graph,
      BwrapSandbox(),
      log_dir=log_dir,
      extra_ro_binds=((seed_store, str(seed_store)),),
    )
    results: dict[str, dict[str, str]] = {}
    for name, package in _seed_userland_packages().items():
      result = engine.build(plan.derivation(package))
      results[name] = {key: value.path for key, value in result.outputs.items()}
    return results
  finally:
    store.close()


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--cc', required=True, type=Path, help='seed GCC')
  parser.add_argument(
    '--store-dir', required=True, type=Path, help='store for the built userland'
  )
  parser.add_argument('--db', required=True, type=Path)
  parser.add_argument('--log-dir', required=True, type=Path)
  parser.add_argument(
    '--seed-store',
    type=Path,
    default=None,
    help='seed store to expose read-only (default: inferred from --cc)',
  )
  arguments = parser.parse_args(argv)
  results = build_seed_userland(
    cc=arguments.cc,
    seed_store=arguments.seed_store,
    store_dir=arguments.store_dir,
    db=arguments.db,
    log_dir=arguments.log_dir,
  )
  json.dump(results, sys.stdout, indent=2)
  sys.stdout.write('\n')
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
