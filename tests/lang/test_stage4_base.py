'''Invariants for the stage-4-glbic base package set.'''

from __future__ import annotations

from sods.pkgs.base4 import (
  bash_stage4,
  cc_stage4,
  coreutils_stage4,
  gawk_stage4,
  grep_stage4,
  gzip_stage4,
  openssl_stage4,
  perl_stage4,
  pkgconf_stage4,
  python_stage4,
  sed_stage4,
  stage4_sysroot,
  tar_stage4,
  xz_stage4,
  zstd_stage4,
)
from sods.pkgs.phases import Shell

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


def _script(package, phase: str) -> str:
  steps = package.effective_phases.get(phase).steps
  assert steps
  step = steps[0]
  assert isinstance(step, Shell)
  return step.script.value


def test_cc_stage4_targets_stage4_glibc() -> None:
  names = {package.store_name for package in cc_stage4.inputs}
  assert {'gcc-12.5.0-stage3', 'stage4-sysroot-0', 'glibc-2.41-stage4'} <= names
  install = _script(cc_stage4, 'install')
  assert '--sysroot=' in install
  assert 'glibc-2.41-stage4' in install


def test_stage4_sysroot_uses_stage4_glibc() -> None:
  names = {package.store_name for package in stage4_sysroot.inputs}
  assert {'glibc-2.41-stage4', 'linux-headers-6.6.30'} <= names


def test_every_base_package_uses_the_stage4_toolchain() -> None:
  for package in PACKAGES:
    names = {dependency.store_name for dependency in package.inputs}
    assert 'cc-stage4-12.5.0' in names, package.store_name
    assert 'glibc-2.41-stage4' in names, package.store_name
    assert package.version.endswith('-stage4'), package.store_name


def test_perl_rewrites_stage2_input_names() -> None:
  configure = _script(perl_stage4, 'perl-configure')
  sanitize = _script(perl_stage4, 'sanitize-build-paths')
  assert 'stage4-sysroot-0' in configure
  assert 'glibc-2.41-stage4' in configure
  assert 'gcc-12.5.0-stage3' in sanitize
  assert 'gcc-12.5.0-stage2' not in configure + sanitize
  assert 'modern-sysroot-0' not in configure + sanitize


def test_openssl_uses_the_stage4_perl() -> None:
  names = {package.store_name for package in openssl_stage4.inputs}
  assert 'perl-5.38.2-stage4' in names
  assert 'perl-5.38.2-stage4' in _script(openssl_stage4, 'openssl-configure')
