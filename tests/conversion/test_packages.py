from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from sods.core.hashing import Hash
from sods.pkgs import (
  bash,
  bc,
  bison,
  bzip2,
  coreutils,
  diffutils,
  ed,
  file,
  findutils,
  flex,
  gawk,
  grep,
  gzip,
  hello,
  lzip,
  m4,
  make,
  ncurses,
  patch,
  python_attrs,
  readline,
  sed,
  sqlite,
  tar,
  which,
  xz,
  zlib,
  zstd,
)
from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.package import Package
from sods.pkgs.phases import Shell

FIXTURES = Path(__file__).parents[1] / 'fixtures' / 'guix'

PACKAGES: dict[str, Package] = {
  'bash': bash,
  'bc': bc,
  'bison': bison,
  'bzip2': bzip2,
  'coreutils': coreutils,
  'diffutils': diffutils,
  'ed': ed,
  'file': file,
  'flex': flex,
  'gawk': gawk,
  'findutils': findutils,
  'grep': grep,
  'gzip': gzip,
  'hello': hello,
  'lzip': lzip,
  'm4': m4,
  'ncurses': ncurses,
  'make': make,
  'patch': patch,
  'which': which,
  'xz': xz,
  'zlib': zlib,
  'sed': sed,
  'sqlite': sqlite,
  'tar': tar,
  'python-attrs': python_attrs,
  'readline': readline,
  'zstd': zstd,
}
GNU_PACKAGES = (
  'bash',
  'bc',
  'bison',
  'bzip2',
  'coreutils',
  'diffutils',
  'ed',
  'file',
  'findutils',
  'flex',
  'gawk',
  'grep',
  'gzip',
  'hello',
  'lzip',
  'm4',
  'make',
  'ncurses',
  'patch',
  'readline',
  'sed',
  'which',
  'xz',
  'zlib',
  'zstd',
  'sqlite',
  'tar',
)
PYPROJECT_PHASES = ('unpack', 'build')

# Phases a converted package adds on top of Guix's %standard-phases, as its
# Guix counterpart does with modify-phases.
GUIX_PACKAGE_PHASES = frozenset(
  {
    'adjust-tests',
    'disable-test',
    'apply-bash-patches',
    'adjust-test-infrastructure',
    'apply-localstatedir-patch',
    'apply-make-patch',
    'apply-readline-patches',
    'apply-rollup-patch',
    'adjust-library-locations',
    'apply-tar-patches',
    'build-shared-lib',
    'fix-egrep-and-fgrep',
    'install-shared-lib',
    'install-sh-symlink',
    'move-static-lib',
    'link-wide-libraries',
    'move-static-library',
    'patch-command-file-names',
    'patch-scripts',
    'patch-test-suite',
    'patch-timing-sensitive-test',
    'remove-unneeded-shebang',
    'set-shell-file-name',
    'use-absolute-name-of-gzip',
  }
)


def fixture(name: str) -> dict[str, Any]:
  return json.loads((FIXTURES / f'{name}.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('name', sorted(PACKAGES))
def test_c0_metadata_matches_the_guix_fixture(name: str) -> None:
  package = PACKAGES[name]
  metadata = fixture(name)
  assert package.name == metadata['name']
  assert package.version == metadata['version']
  assert package.source is not None
  assert package.source.sha256 == Hash.from_base32(metadata['source']['sha256_base32'])
  assert package.build_system.name == metadata['build_system']
  if name == 'hello':
    # The first pure conversion draws its toolchain from the seed chain.
    assert package.impure_host_toolchain is False
    assert package.builder is not None
  else:
    assert package.impure_host_toolchain is True


@pytest.mark.parametrize('name', GNU_PACKAGES)
def test_c1_gnu_phases_are_an_ordered_subset_of_guix(name: str) -> None:
  package = PACKAGES[name]
  guix = tuple(
    json.loads((FIXTURES / 'gnu-phases.json').read_text(encoding='utf-8'))['phases']
  )
  ours = package.effective_phases.names()
  standard = set(guix)
  assert set(ours) <= standard | GUIX_PACKAGE_PHASES
  # The standard phases keep Guix's relative order; package-specific phases
  # slot in around them.
  assert tuple(phase for phase in ours if phase in standard) == tuple(
    phase for phase in guix if phase in set(ours)
  )


def test_c1_pyproject_phases_are_the_expected_contract() -> None:
  assert python_attrs.effective_phases.names() == PYPROJECT_PHASES


def test_gzip_matches_the_guix_arguments() -> None:
  assert [flag.value for flag in gzip.configure_flags] == ['ac_cv_prog_LESS="less"']
  names = gzip.effective_phases.names()
  assert 'use-absolute-name-of-gzip' in names
  assert names.index('use-absolute-name-of-gzip') > names.index('unpack')
  assert names.index('use-absolute-name-of-gzip') < names.index('configure')
  assert gzip.effective_phases.get('check').steps == ()


def test_make_matches_the_guix_arguments() -> None:
  assert [flag.value for flag in make.configure_flags] == ['--without-guile']


def test_patch_matches_the_guix_arguments() -> None:
  assert [package.name for package in patch.native_inputs] == ['ed']
  assert patch.configure_flags == ()


def test_readline_matches_the_guix_arguments() -> None:
  assert len(readline.sources) == 13
  assert 'apply-readline-patches' in readline.effective_phases.names()
  patch = readline.effective_phases.get('apply-readline-patches').steps[0]
  assert isinstance(patch, Shell)
  # Link ncurses after the objects: toolchains with --as-needed by default
  # drop libraries that appear before the objects that need them.
  assert 'SHLIB_LIBS = @SHLIB_LIBS@ -lncurses' in patch.script.value
  assert '@SHLIB_XLDFLAGS@ -lncurses' not in patch.script.value


def test_bc_matches_the_guix_arguments() -> None:
  assert [package.name for package in bc.native_inputs] == ['ed']
  assert [flag.value for flag in bc.configure_flags] == ['--without-readline']
  assert bc.effective_phases.get('check').steps == ()
  build = bc.effective_phases.get('build').steps[0]
  assert isinstance(build, Shell)
  assert 'make -C bc' in build.script.value


def test_bison_skips_the_long_autotest_suite() -> None:
  assert bison.effective_phases.get('check').steps == ()


def test_ncurses_matches_the_guix_arguments() -> None:
  names = ncurses.effective_phases.names()
  assert 'link-wide-libraries' in names
  assert 'apply-rollup-patch' in names
  assert ncurses.outputs == ('out', 'doc')
  configure = ncurses.effective_phases.get('configure').steps[0]
  assert isinstance(configure, Shell)
  assert '--enable-widec' in configure.script.value
  assert '--mandir="$doc/share/man"' in configure.script.value


def test_zstd_matches_the_guix_arguments() -> None:
  assert zstd.outputs == ('out', 'lib', 'static')
  names = zstd.effective_phases.names()
  assert 'patch-command-file-names' in names
  assert 'adjust-library-locations' in names
  install = zstd.effective_phases.get('install').steps[0]
  assert isinstance(install, Shell)
  assert 'libdir="$lib/lib"' in install.script.value


def test_m4_matches_the_guix_arguments() -> None:
  assert 'disable-test' in m4.effective_phases.names()


def test_hello_is_a_pure_bootstrap_build() -> None:
  assert hello.impure_host_toolchain is False
  assert hello.builder is bootstrap_binaries
  inputs = {package.store_name for package in hello.inputs}
  assert {
    'bootstrap-binaries-20131110',
    'binutils-2.42',
    'linux-headers-6.6.30',
    'glibc-2.41',
    'gnu-make-4.4.1',
    'cc-glibc-12.5.0',
    'modern-sysroot-0',
    'findutils-4.10.0',
  } <= inputs
  check = hello.effective_phases.get('check').steps[0]
  assert isinstance(check, Shell)
  assert 'Hello, world!' in check.script.value


def test_bash_matches_the_guix_arguments() -> None:
  assert len(bash.sources) == 37
  assert [package.name for package in bash.native_inputs] == ['readline', 'ncurses']
  configure = bash.effective_phases.get('configure').steps[0]
  assert isinstance(configure, Shell)
  assert '--without-bash-malloc' in configure.script.value
  assert '--with-installed-readline' in configure.script.value
  assert 'readline-8.2.13' in configure.script.value
  names = bash.effective_phases.names()
  assert 'apply-bash-patches' in names
  assert 'install-sh-symlink' in names


def test_gawk_matches_the_guix_arguments() -> None:
  assert 'adjust-test-infrastructure' in gawk.effective_phases.names()
  assert [flag.value for flag in gawk.configure_flags] == [
    'CFLAGS=-O2 -g -Wno-error=incompatible-pointer-types'
  ]


def test_coreutils_matches_the_guix_arguments() -> None:
  assert 'adjust-tests' in coreutils.effective_phases.names()


def test_bzip2_matches_the_guix_arguments() -> None:
  assert bzip2.outputs == ('out', 'static')
  names = bzip2.effective_phases.names()
  for phase in (
    'build-shared-lib',
    'install-shared-lib',
    'move-static-lib',
    'patch-scripts',
  ):
    assert phase in names
  assert names.index('build-shared-lib') < names.index('build')
  assert names.index('install-shared-lib') > names.index('install')


def test_ed_matches_the_guix_arguments() -> None:
  assert [package.name for package in ed.native_inputs] == ['lzip']
  assert [flag.value for flag in ed.configure_flags] == ['CC=gcc']
  assert 'patch-test-suite' in ed.effective_phases.names()


def test_tar_matches_the_guix_arguments() -> None:
  assert [flag.value for flag in tar.configure_flags] == ['--disable-acl']
  assert [package.name for package in tar.native_inputs] == ['zstd']
  names = tar.effective_phases.names()
  assert 'apply-tar-patches' in names
  assert 'set-shell-file-name' in names
  assert names.index('apply-tar-patches') > names.index('unpack')
  assert names.index('set-shell-file-name') > names.index('configure')
  assert names.index('set-shell-file-name') < names.index('build')


def test_findutils_matches_the_guix_arguments() -> None:
  assert [flag.value for flag in findutils.configure_flags] == ['--localstatedir=/var']
  assert 'apply-localstatedir-patch' in findutils.effective_phases.names()


def test_grep_matches_the_guix_arguments() -> None:
  assert [flag.value for flag in grep.configure_flags] == ['--enable-perl-regexp']
  names = grep.effective_phases.names()
  assert 'patch-timing-sensitive-test' in names
  assert 'fix-egrep-and-fgrep' in names
  assert names.index('patch-timing-sensitive-test') > names.index('unpack')
  assert names.index('fix-egrep-and-fgrep') > names.index('install')


def test_sqlite_configure_flags_match_the_transcription() -> None:
  assert [flag.value for flag in sqlite.configure_flags] == [
    'CFLAGS=-O2 -g -DSQLITE_SECURE_DELETE -DSQLITE_ENABLE_FTS3 '
    '-DSQLITE_ENABLE_UNLOCK_NOTIFY -DSQLITE_ENABLE_COLUMN_METADATA'
  ]
