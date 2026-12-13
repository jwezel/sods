'''Stage-2 glibc and C compiler wrapper invariants.'''

from __future__ import annotations

from sods.pkgs.modern import (
  binutils_stage2,
  cc_glibc,
  gcc_stage2,
  glibc,
  glibc_stage2,
  gxx_bridge,
  linux_headers,
  modern_sysroot,
)
from sods.pkgs.base import (
  bash_pure,
  coreutils_pure,
  gawk_pure,
  grep_pure,
  gzip_pure,
  openssl_pure,
  perl_pure,
  pkgconf_pure,
  python_pure,
  sed_pure,
  tar_pure,
  xz_pure,
  zstd_pure,
)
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


def test_gcc_stage2_is_a_real_build() -> None:
  assert gcc_stage2.version == '12.5.0-stage2'
  assert gcc_stage2.builder is not None
  names = {package.store_name for package in gcc_stage2.inputs}
  assert {'gcc-12.5.0', 'gxx-bridge-5.5.0', 'modern-sysroot-0'} <= names
  configure = gcc_stage2.effective_phases.get('configure').steps[0]
  assert isinstance(configure, Shell)
  assert '--with-sysroot=' in configure.script.value


def test_cc_glibc_supplies_the_target_runtime_paths() -> None:
  install = cc_glibc.effective_phases.get('install').steps[0]
  assert isinstance(install, Shell)
  assert '-dynamic-linker' in install.script.value
  assert '-rpath' in install.script.value
  assert 'gcc-12.5.0-stage2' in install.script.value


def test_stage2_binutils_and_glibc_use_the_new_compiler() -> None:
  for package in (binutils_stage2, glibc_stage2):
    names = {item.store_name for item in package.inputs}
    assert 'gcc-12.5.0-stage2' in names
  assert modern_sysroot.name == 'modern-sysroot'
  assert gxx_bridge.name == 'gxx-bridge'


def test_coreutils_is_a_pure_stage2_build() -> None:
  assert coreutils_pure.impure_host_toolchain is False
  names = {package.store_name for package in coreutils_pure.inputs}
  assert {'cc-glibc-12.5.0', 'glibc-2.41', 'binutils-2.42'} <= names
  assert coreutils_pure.effective_phases.get('check').steps


def test_the_pure_base_set_links_the_stage2_toolchain() -> None:
  for package in (
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    tar_pure,
    gawk_pure,
    gzip_pure,
    xz_pure,
    zstd_pure,
    pkgconf_pure,
    openssl_pure,
    perl_pure,
    python_pure,
  ):
    assert package.impure_host_toolchain is False
    names = {item.store_name for item in package.inputs}
    assert {'cc-glibc-12.5.0', 'glibc-2.41', 'binutils-2.42'} <= names


def test_bash_uses_its_bundled_readline() -> None:
  assert bash_pure.impure_host_toolchain is False
  assert bash_pure.native_inputs == ()
  configure = bash_pure.effective_phases.get('configure').steps[0]
  assert isinstance(configure, Shell)
  assert '--without-bash-malloc' in configure.script.value
  assert '--with-installed-readline' not in configure.script.value


def test_compression_packages_keep_their_declared_outputs() -> None:
  assert xz_pure.outputs == ('out', 'static')
  assert zstd_pure.outputs == ('out', 'lib', 'static')
  assert zstd_pure.env['CC'].value == 'cc'


def test_pkgconf_installs_the_compatibility_name() -> None:
  assert pkgconf_pure.impure_host_toolchain is False
  names = {package.store_name for package in pkgconf_pure.inputs}
  assert {'cc-glibc-12.5.0', 'glibc-2.41'} <= names
  install = pkgconf_pure.effective_phases.get('install-pkg-config').steps[0]
  assert isinstance(install, Shell)
  assert 'pkg-config' in install.script.value


def test_openssl_uses_the_pure_perl_build() -> None:
  assert openssl_pure.impure_host_toolchain is False
  names = {package.store_name for package in openssl_pure.inputs}
  assert {'perl-5.38.2', 'cc-glibc-12.5.0', 'glibc-2.41'} <= names
  configure = openssl_pure.effective_phases.get('openssl-configure').steps[0]
  assert isinstance(configure, Shell)
  assert 'HASHBANGPERL' in configure.script.value
  assert 'CC=cc' in configure.script.value


def test_perl_is_a_pure_tool_build() -> None:
  assert perl_pure.impure_host_toolchain is False
  names = {package.store_name for package in perl_pure.inputs}
  assert {'modern-sysroot-0', 'gcc-12.5.0-stage2'} <= names


def test_python_is_a_pure_stage2_build() -> None:
  assert python_pure.impure_host_toolchain is False
  assert python_pure.version == '3.11.9-stage2'
  names = {package.store_name for package in python_pure.inputs}
  assert {'cc-glibc-12.5.0', 'glibc-2.41'} <= names
  assert python_pure.effective_phases.get('check-installed').steps


def test_perl_normalizes_build_metadata() -> None:
  names = perl_pure.effective_phases.names()
  assert 'normalize-timestamps' in names
  assert 'normalize-archives' in names
  configure = perl_pure.effective_phases.get('perl-configure').steps[0]
  assert isinstance(configure, Shell)
  assert 'cf_time=' in configure.script.value
