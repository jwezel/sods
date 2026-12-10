'''Offline tests for the first source-built bootstrap tool.'''

from __future__ import annotations

from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.commencement import (
  bootstrap_sysroot,
  build_utils,
  gcc_4_9,
  gcc_5,
  gcc_7,
  gcc_10,
  gcc_12,
  gnu_make,
  python_3_11,
)
from sods.pkgs.package import Package
from sods.pkgs.phases import Shell


def _scripts(package: Package) -> str:
  return '\n'.join(
    step.script.value
    for phase in package.effective_phases.items
    for step in phase.steps
    if isinstance(step, Shell)
  )


def test_gnu_make_is_a_pure_bootstrap_build() -> None:
  assert gnu_make.builder is bootstrap_binaries
  assert gnu_make.impure_host_toolchain is False
  assert gnu_make.source is not None
  assert (
    gnu_make.source.sha256.base32()
    == '1cwgcmwdn7gqn5da2ia91gkyiqs9birr10sy5ykpkaxzcwfzn5nx'
  )
  assert {package.name for package in gnu_make.inputs} == {
    'bootstrap-binaries',
    'bootstrap-binutils',
    'bootstrap-gcc',
    'bootstrap-glibc',
    'bootstrap-linux-headers',
  }
  scripts = _scripts(gnu_make)
  assert '--without-guile' in scripts
  assert '--disable-nls' in scripts
  assert '--disable-dependency-tracking' in scripts
  assert './build.sh' in scripts
  assert './make install' in scripts


def test_gcc_4_9_uses_the_merged_sysroot() -> None:
  assert gcc_4_9.builder is bootstrap_binaries
  assert gcc_4_9.impure_host_toolchain is False
  assert gcc_4_9.source is not None
  assert (
    gcc_4_9.source.sha256.base32()
    == '14l06m7nvcvb0igkbip58x59w3nq6315k6jcz3wr9ch1rn9d44bc'
  )
  assert [source.name for source in gcc_4_9.sources] == ['gmp', 'mpfr', 'mpc']
  assert bootstrap_sysroot in gcc_4_9.inputs
  assert build_utils in gcc_4_9.inputs
  assert gnu_make in gcc_4_9.inputs
  scripts = _scripts(gcc_4_9)
  assert '--with-native-system-header-dir="$sysroot/usr/include"' in scripts
  assert '-fpermissive' in scripts
  assert 'CFLAGS_FOR_TARGET' in scripts
  assert 'make -j16' in scripts
  assert 'hello.c' in scripts


def test_bootstrap_sysroot_merges_glibc_and_linux_headers() -> None:
  assert bootstrap_sysroot.builder is bootstrap_binaries
  assert {package.name for package in bootstrap_sysroot.inputs} == {
    'bootstrap-binaries',
    'bootstrap-glibc',
    'bootstrap-linux-headers',
  }
  scripts = _scripts(bootstrap_sysroot)
  assert '"$glibc/include/."' in scripts
  assert '"$headers/include/."' in scripts
  assert '"$glibc/lib/."' in scripts


def test_build_utils_provides_cmp() -> None:
  assert build_utils.builder is bootstrap_binaries
  scripts = _scripts(build_utils)
  assert 'bin/cmp' in scripts
  assert 'sha256sum' in scripts


def test_gcc_5_is_built_with_gcc_4_9() -> None:
  assert gcc_5.builder is bootstrap_binaries
  assert gcc_5.impure_host_toolchain is False
  assert gcc_5.source is not None
  assert (
    gcc_5.source.sha256.base32()
    == '11zd1hgzkli3b2v70qsm2hyqppngd4616qc96lmm9zl2kl9yl32k'
  )
  assert [source.name for source in gcc_5.sources] == ['gmp', 'mpfr', 'mpc']
  assert gcc_4_9 in gcc_5.inputs
  assert gnu_make in gcc_5.inputs
  scripts = _scripts(gcc_5)
  assert 'all-gcc all-target-libgcc all-target-libstdc++-v3' in scripts
  assert 'install-gcc install-target-libgcc install-target-libstdc++-v3' in scripts
  assert 'bootstrap-gcc' in scripts
  assert '5.5.0' in scripts


def test_gcc_7_is_built_with_gcc_5() -> None:
  assert gcc_7.builder is bootstrap_binaries
  assert gcc_7.impure_host_toolchain is False
  assert gcc_7.source is not None
  assert (
    gcc_7.source.sha256.base32()
    == '0qg6kqc5l72hpnj4vr6l0p69qav0rh4anlkk3y55540zy3klc6dq'
  )
  assert [source.name for source in gcc_7.sources] == ['gmp', 'mpfr', 'mpc']
  assert gcc_5 in gcc_7.inputs
  assert gnu_make in gcc_7.inputs
  scripts = _scripts(gcc_7)
  assert 'all-gcc all-target-libgcc' in scripts
  assert 'install-gcc install-target-libgcc' in scripts
  assert 'static-libstdc++' in scripts
  assert '7.5.0' in scripts


def test_gcc_10_is_built_with_gcc_7() -> None:
  assert gcc_10.builder is bootstrap_binaries
  assert gcc_10.impure_host_toolchain is False
  assert gcc_10.source is not None
  assert (
    gcc_10.source.sha256.base32()
    == '1h87lcfaga0ydsf4pkhwlnjr8mky5ix8npbv6iy3jvzlzm1ra415'
  )
  assert [source.name for source in gcc_10.sources] == ['gmp', 'mpfr', 'mpc']
  assert gcc_7 in gcc_10.inputs
  assert gcc_5 in gcc_10.inputs
  assert gnu_make in gcc_10.inputs
  scripts = _scripts(gcc_10)
  assert 'all-gcc all-target-libgcc' in scripts
  assert 'install-gcc install-target-libgcc' in scripts
  assert 'static-libstdc++' in scripts
  assert '10.5.0' in scripts


def test_gcc_12_is_built_with_gcc_10() -> None:
  assert gcc_12.builder is bootstrap_binaries
  assert gcc_12.impure_host_toolchain is False
  assert gcc_12.source is not None
  assert (
    gcc_12.source.sha256.base32()
    == '1cv282mipca0s9f64c3vza7a1hd4q54lvcdmqmk5wq841wykgkbi'
  )
  assert [source.name for source in gcc_12.sources] == ['gmp', 'mpfr', 'mpc']
  assert gcc_10 in gcc_12.inputs
  assert gcc_5 in gcc_12.inputs
  assert gnu_make in gcc_12.inputs
  scripts = _scripts(gcc_12)
  assert 'all-gcc all-target-libgcc' in scripts
  assert 'install-gcc install-target-libgcc' in scripts
  assert 'static-libstdc++' in scripts
  assert '12.5.0' in scripts


def test_python_is_built_with_gcc_12() -> None:
  assert python_3_11.builder is bootstrap_binaries
  assert python_3_11.impure_host_toolchain is False
  assert python_3_11.source is not None
  assert (
    python_3_11.source.sha256.base32()
    == '11svljymlyx5rmcxmjvak0g3s2inv43491kc2a8hclgw4djqj7lv'
  )
  assert gcc_12 in python_3_11.inputs
  assert gnu_make in python_3_11.inputs
  scripts = _scripts(python_3_11)
  assert '--with-ensurepip=no' in scripts
  assert '--disable-test-modules' in scripts
  assert 'python3' in scripts
