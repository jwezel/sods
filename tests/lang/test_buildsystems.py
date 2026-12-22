'''The GNU build-system phases that mirror Guix's standard phases.'''

from __future__ import annotations

from sods.pkgs.buildsystems import (
  BOOTSTRAP_SCRIPT,
  COMPRESS_DOCUMENTATION_SCRIPT,
  gnu_build_system,
)
from sods.pkgs.packages.sqlite import sqlite
from sods.pkgs.packages.zlib import zlib
from sods.pkgs.phases import Shell


def test_gnu_phases_include_strip_and_documentation() -> None:
  names = gnu_build_system.phases.names()
  assert names[-4:] == (
    'strip',
    'make-dynamic-linker-cache',
    'install-license-files',
    'compress-documentation',
  )


def test_bootstrap_phase_runs_autoreconf_before_configure() -> None:
  names = gnu_build_system.phases.names()
  assert names.index('bootstrap') + 1 == names.index('configure')
  assert 'autoreconf -vif' in BOOTSTRAP_SCRIPT.value
  assert '[ -f configure.ac ]' in BOOTSTRAP_SCRIPT.value


def test_documentation_phase_compresses_man_and_info() -> None:
  script = COMPRESS_DOCUMENTATION_SCRIPT.value
  assert 'zstd -19' in script
  assert 'zstd-[^=]*=//p' in script
  assert '$zstd_input/bin/zstd' in script
  assert 'command -v zstd' not in script
  assert 'gzip --best --no-name' in script
  assert 'share/man' in script
  assert 'share/info/dir' in script


def test_zlib_and_sqlite_split_their_static_libraries() -> None:
  for package, library in ((zlib, 'libz.a'), (sqlite, 'libsqlite3.a')):
    assert package.outputs == ('out', 'static')
    assert 'move-static-library' in package.effective_phases.names()
    steps = package.effective_phases.get('move-static-library').steps
    assert isinstance(steps[0], Shell)
    assert library in steps[0].script.value
    assert '$static' in steps[0].script.value
