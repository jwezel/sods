'''Invariants that keep the pure base free of build-machine paths.

The base closure has no bootstrap or stage-2 nodes once build-only paths are
removed from installed metadata: glibc debug info, bash's loadable-builtin
sample makefile, generated grep wrappers, and Python/Perl configuration.
'''

from __future__ import annotations

from sods.pkgs.base import bash_pure, gzip_pure, perl_pure, python_pure, zstd_pure
from sods.pkgs.modern import glibc
from sods.pkgs.phases import Shell


def _script(package, phase: str) -> str:
  steps = package.effective_phases.get(phase).steps
  assert steps
  step = steps[0]
  assert isinstance(step, Shell)
  return step.script.value


def test_glibc_strips_build_metadata() -> None:
  assert 'strip' in glibc.effective_phases.names()
  assert '--strip-unneeded' in _script(glibc, 'strip')
  names = {package.name for package in glibc.inputs}
  assert 'findutils' in names


def test_bash_drops_the_builder_makefile_include() -> None:
  assert 'remove-build-metadata' in bash_pure.effective_phases.names()
  assert 'Makefile.inc' in _script(bash_pure, 'remove-build-metadata')


def test_gzip_and_zstd_wrappers_use_path_grep() -> None:
  for package, script in ((gzip_pure, 'zgrep'), (zstd_pure, 'zstdgrep')):
    assert 'fix-scripts' in package.effective_phases.names()
    body = _script(package, 'fix-scripts')
    assert '$bootstrap/bin/grep|grep' in body
    assert script in body


def test_python_sanitizes_sysconfig_metadata() -> None:
  assert 'sanitize-build-paths' in python_pure.effective_phases.names()
  body = _script(python_pure, 'sanitize-build-paths')
  assert '_sysconfigdata' in body
  assert '__pycache__' in body


def test_perl_sanitizes_config_and_linker_rpath() -> None:
  assert 'sanitize-build-paths' in perl_pure.effective_phases.names()
  body = _script(perl_pure, 'sanitize-build-paths')
  assert 'Config_heavy.pl' in body
  assert 'CORE/config.h' in body
  configure = _script(perl_pure, 'perl-configure')
  assert 'newargs' in configure
  assert '-rpath=' in configure
