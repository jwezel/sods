'''Pure base-runtime packages built with the stage-2 toolchain.'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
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

from sods.pkgs.buildsystems import Shell as _Shell
from sods.pkgs.packages.bash import bash as _bash

_configure_bash_pure = _Shell(
  Text(r'''./configure --prefix="$out" --without-bash-malloc \
  CPPFLAGS='-DDEFAULT_PATH_VALUE=\"/no-such-path\" -DSTANDARD_UTILS_PATH=\"/no-such-path\" -DNON_INTERACTIVE_LOGIN_SHELLS -DSSH_SOURCE_BASHRC -DSYS_BASHRC=\"/etc/bashrc\"' \
  CFLAGS='-O2 -g' ''')
)

bash_pure = _bash.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  native_inputs=(),
  configure_flags=(),
  phases=_bash.effective_phases.replace('configure', (_configure_bash_pure,)).replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/bash" --version | grep -q "GNU bash" && '
          'test "$("$out/bin/bash" -c "echo $((6 * 7))")" = 42 && '
          'test "$("$out/bin/sh" -c "echo ok")" = ok'
        )
      ),
    ),
  ),
)

__all__ += ['bash_pure']

from sods.pkgs.packages.gawk import gawk as _gawk
from sods.pkgs.packages.gzip import gzip as _gzip
from sods.pkgs.packages.xz import xz as _xz
from sods.pkgs.packages.zstd import zstd as _zstd
from sods.pkgs.buildsystems import gnu_build_system as _gnu

gawk_pure = _gawk.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_gnu.phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/gawk" --version | grep -q "GNU Awk" && '
          'test "$("$out/bin/gawk" \'BEGIN { print 6 * 7 }\')" = 42'
        )
      ),
    ),
  ),
)

gzip_pure = _gzip.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_gzip.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/gzip" --version | grep -q "gzip" && '
          'echo payload | "$out/bin/gzip" -c | "$out/bin/gzip" -dc | grep -qx payload'
        )
      ),
    ),
  ),
)

xz_pure = _xz.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_xz.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/xz" --version | grep -q "xz" && '
          'echo payload | "$out/bin/xz" -c | "$out/bin/xz" -dc | grep -qx payload'
        )
      ),
    ),
  ),
)

zstd_pure = _zstd.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  env=Map.of(CC=Text('cc')),
  phases=_zstd.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/zstd" --version | grep -q "v1.5.7" && '
          'echo payload | "$out/bin/zstd" -q -c | "$out/bin/zstd" -dc | grep -qx payload'
        )
      ),
    ),
  ),
)

__all__ += ['gawk_pure', 'gzip_pure', 'xz_pure', 'zstd_pure']
