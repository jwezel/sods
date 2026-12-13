'''Prepared-store checks for the stage-3 compiler and stage-4 glibc.'''

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from sods.lang.plan import PackagePlan
from sods.pkgs.modern import glibc
from sods.pkgs.stage3 import gcc_stage3, glibc_stage4, stage3_sysroot
from sods.store.store import LocalStore

pytestmark = pytest.mark.network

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


@pytest.mark.skipif(
  not os.environ.get('SODS_PURE_STORE') or not os.environ.get('SODS_PURE_DB'),
  reason='set SODS_PURE_STORE and SODS_PURE_DB to a prepared pure store',
)
def test_stage4_glibc_closure_and_stage3_compiler() -> None:
  store = LocalStore(os.environ['SODS_PURE_STORE'], Path(os.environ['SODS_PURE_DB']))
  try:
    plan = PackagePlan(store)
    glibc_path = plan.graph.output_paths(plan.derivation(glibc_stage4))['out']
    if not store.is_valid_path(glibc_path):
      pytest.skip('stage-3 toolchain is not built in this store')

    gcc_path = plan.graph.output_paths(plan.derivation(gcc_stage3))['out']
    sysroot_path = plan.graph.output_paths(plan.derivation(stage3_sysroot))['out']

    glibc_closure = store.closure([glibc_path])
    assert {path.basename for path in glibc_closure} == {glibc_path.basename}

    gcc_closure = store.closure([gcc_path])
    seeds = [
      str(path)
      for path in gcc_closure
      if path != gcc_path and any(marker in str(path) for marker in SEED_MARKERS)
    ]
    assert seeds == []

    base_glibc = plan.graph.output_paths(plan.derivation(glibc))['out']
    sysroot_closure = store.closure([sysroot_path])
    assert {path.basename for path in sysroot_closure} == {
      sysroot_path.basename,
      base_glibc.basename,
    }
  finally:
    store.close()

  program = Path('/tmp') / 'sods-stage3-hello.c'
  program.write_text('int main(void){return 42;}\n')
  binary = program.with_suffix('')
  subprocess.run(
    [
      f'{gcc_path.path}/bin/gcc',
      str(program),
      '-o',
      str(binary),
      f'-Wl,-rpath,{glibc_path.path}/lib',
      f'-Wl,-dynamic-linker,{glibc_path.path}/lib/ld-linux-x86-64.so.2',
    ],
    check=True,
  )
  completed = subprocess.run([str(binary)], check=False)
  assert completed.returncode == 42
