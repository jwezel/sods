'''Pure base-runtime packages built with the stage-2 toolchain.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.commencement import gnu_make
from sods.pkgs.kernel import binutils_2_42
from sods.pkgs.modern import cc_glibc, findutils_stage1, glibc
from sods.pkgs.packages.coreutils import coreutils
from sods.pkgs.phases import Shell

coreutils_pure = coreutils.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    binutils_2_42,
    cc_glibc,
    glibc,
    gnu_make,
    findutils_stage1,
  ),
  phases=gnu_build_system.phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/ls" --version | grep -q "GNU coreutils" && '
          'test "$("$out/bin/echo" hi)" = hi'
        )
      ),
    ),
  ),
  configure_flags=(Text('--disable-libcap'), Text('--disable-nls')),
)

__all__ = ['coreutils_pure']
