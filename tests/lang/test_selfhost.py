'''Invariants for the stage-3 self-hosting attempt.'''

from __future__ import annotations

from sods.pkgs.phases import Shell
from sods.pkgs.selfhost import cc_stage2, glibc_stage3, stage2_sysroot


def test_stage2_sysroot_uses_the_rebuilt_glibc() -> None:
  names = {package.store_name for package in stage2_sysroot.inputs}
  assert {'glibc-2.41-stage2', 'linux-headers-6.6.30'} <= names


def test_cc_stage2_targets_the_rebuilt_glibc() -> None:
  install = cc_stage2.effective_phases.get('install').steps[0]
  assert isinstance(install, Shell)
  assert 'gcc-12.5.0-stage2' in install.script.value
  assert '-dynamic-linker' in install.script.value


def test_glibc_stage3_uses_the_stage2_compiler() -> None:
  assert glibc_stage3.version == '2.41-stage3'
  names = {package.store_name for package in glibc_stage3.inputs}
  assert {'cc-stage2-12.5.0', 'glibc-2.41-stage2', 'binutils-2.42-stage2'} <= names
