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

from sods.pkgs.packages.grep import grep as _grep
from sods.pkgs.packages.sed import sed as _sed
from sods.pkgs.packages.tar import tar as _tar

_BASE_INPUTS = (
  bootstrap_binaries,
  binutils_2_42,
  cc_glibc,
  glibc,
  gnu_make,
  findutils_stage1,
)

sed_pure = _sed.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=gnu_build_system.phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/sed" --version | grep -q "GNU sed" && '
          'test "$(echo x | "$out/bin/sed" s/x/y/)" = y'
        )
      ),
    ),
  ),
)

grep_pure = _grep.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_grep.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/grep" --version | grep -q "GNU grep" && '
          'test "$(echo x | "$out/bin/grep" x)" = x'
        )
      ),
    ),
  ),
  configure_flags=(Text('--disable-perl-regexp'),),
)

tar_pure = _tar.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  native_inputs=(),
  phases=_tar.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/tar" --version | grep -q "GNU tar" && '
          'mkdir -p "$TMPDIR/tar-check" && '
          'echo payload > "$TMPDIR/tar-check/file" && '
          '"$out/bin/tar" -cf "$TMPDIR/tar-check/a.tar" '
          '-C "$TMPDIR/tar-check" file && '
          '"$out/bin/tar" -tf "$TMPDIR/tar-check/a.tar" | grep -x file'
        )
      ),
    ),
  ),
)

__all__ += ['sed_pure', 'grep_pure', 'tar_pure']
