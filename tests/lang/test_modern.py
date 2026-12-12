'''Stage-2 glibc and C compiler wrapper invariants.'''

from __future__ import annotations

from sods.pkgs.modern import gcc_modern, glibc, linux_headers
from sods.pkgs.phases import Shell


def test_glibc_is_a_modern_pure_build() -> None:
  assert glibc.version == '2.41'
  names = {package.name for package in glibc.inputs}
  assert {'linux-headers', 'm4', 'bison', 'gcc', 'binutils'} <= names
  configure = glibc.effective_phases.get('configure').steps[0]
  assert isinstance(configure, Shell)
  assert '--enable-kernel=4.19' in configure.script.value
  assert '--with-headers=' in configure.script.value


def test_linux_headers_export_the_uapi_tree() -> None:
  build = linux_headers.effective_phases.get('build').steps[0]
  assert isinstance(build, Shell)
  assert 'make -j16 headers' in build.script.value
  assert 'usr/include' in build.script.value


def test_gcc_modern_wraps_the_seed_compiler() -> None:
  install = gcc_modern.effective_phases.get('install').steps[0]
  assert isinstance(install, Shell)
  assert 'x86_64-pc-linux-gnu-gcc-12.5.0' in install.script.value
  assert '-dynamic-linker' in install.script.value
  assert 'glibc-2.41' in install.script.value
