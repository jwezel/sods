'''Invariants for the stage-3 compiler and stage-4 glibc.'''

from __future__ import annotations

from sods.pkgs.phases import Shell
from sods.pkgs.stage3 import gcc_stage2_cxx, gcc_stage3, glibc_stage4, stage3_sysroot


def _script(package, phase: str) -> str:
  steps = package.effective_phases.get(phase).steps
  assert steps
  step = steps[0]
  assert isinstance(step, Shell)
  return step.script.value


def test_stage3_gcc_uses_the_stage2_compilers() -> None:
  assert gcc_stage3.version == '12.5.0-stage3'
  names = {package.store_name for package in gcc_stage3.inputs}
  assert {
    'gcc-12.5.0-stage2',
    'gcc-12.5.0-stage2-cxx',
    'binutils-2.42-stage2',
    'glibc-2.41',
    'stage3-sysroot-0',
  } <= names


def test_stage3_gcc_is_reproducible_and_self_contained() -> None:
  configure = _script(gcc_stage3, 'configure')
  assert '--without-static-standard-libraries' in configure
  assert '-frandom-seed=0' in configure
  assert 'build-tools/cxx' in configure
  prerequisites = _script(gcc_stage3, 'prerequisites')
  assert 'genchecksum.cc' in prerequisites
  assert 'libstdc++.so.6*' in prerequisites
  assert 'install-compiler-runtime' in gcc_stage3.effective_phases.names()
  runtime = _script(gcc_stage3, 'install-compiler-runtime')
  assert 'libstdc++.so.6*' in runtime
  assert 'libgcc_s.so.1' in runtime


def test_stage2_cxx_builds_libstdcxx() -> None:
  assert gcc_stage2_cxx.version == '12.5.0-stage2-cxx'
  build = _script(gcc_stage2_cxx, 'build')
  assert 'all-target-libstdc++-v3' in build


def test_stage4_glibc_is_built_by_stage3_gcc() -> None:
  assert glibc_stage4.version == '2.41-stage4'
  names = {package.store_name for package in glibc_stage4.inputs}
  assert {'gcc-12.5.0-stage3', 'stage3-sysroot-0', 'binutils-2.42-stage2'} <= names
  assert 'strip' in glibc_stage4.effective_phases.names()
  assert 'normalize-archives' in glibc_stage4.effective_phases.names()


def test_stage3_sysroot_uses_the_seed_free_glibc() -> None:
  names = {package.store_name for package in stage3_sysroot.inputs}
  assert {'glibc-2.41', 'linux-headers-6.6.30'} <= names
