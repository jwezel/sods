'''The source-built Linux kernel package.'''

from __future__ import annotations

from sods.pkgs.commencement import gcc_12
from sods.pkgs.kernel import (
  bc,
  binutils_2_42,
  bison,
  elfutils,
  findutils,
  flex,
  linux_kernel,
  zlib,
)
from sods.pkgs.phases import Shell


def _scripts() -> str:
  return '\n'.join(
    step.script.value
    for phase in linux_kernel.effective_phases.items
    for step in phase.steps
    if isinstance(step, Shell)
  )


def test_linux_kernel_is_built_with_gcc_12() -> None:
  assert linux_kernel.source is not None
  assert (
    linux_kernel.source.sha256.base32()
    == '1ilwmgpgvddwkd9nx5999cb6z18scjyq7jklid26k1hg7f35nsmn'
  )
  assert gcc_12 in linux_kernel.inputs
  assert binutils_2_42 in linux_kernel.inputs
  for package in (bison, flex, bc, findutils, zlib, elfutils):
    assert package in linux_kernel.inputs
  assert linux_kernel.impure_host_toolchain is True
  scripts = _scripts()
  assert 'tinyconfig' in scripts
  assert 'bzImage' in scripts
  assert '/usr/bin/gcc' in scripts
  assert 'x86_64-pc-linux-gnu-gcc-12.5.0' in scripts
  assert 'binutils-2.42' in scripts
