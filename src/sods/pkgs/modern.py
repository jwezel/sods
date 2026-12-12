'''Stage-2 toolchain: modern glibc and a C compiler targeting it.

These packages build on the immutable seed chain.  ``glibc`` 2.41 is built
with seed gcc-12, binutils 2.42, the pure m4/bison/findutils packages here,
and Linux 6.6 headers.  ``gcc_modern`` wraps the seed gcc-12 so generated
programs link that glibc instead of the 2018 bootstrap sysroot.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.bootstrap import bootstrap_binaries, bootstrap_binutils
from sods.pkgs.buildsystems import UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.commencement import (
  bootstrap_sysroot,
  build_utils,
  gcc_12,
  gnu_make,
  python_3_11,
)
from sods.pkgs.kernel import binutils_2_42
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell

_STAGE1_INPUTS = (
  bootstrap_binaries,
  binutils_2_42,
  bootstrap_binutils,
  bootstrap_sysroot,
  gcc_12,
  gnu_make,
  build_utils,
)


def _simple_stage1(
  name: str,
  version: str,
  sha256: str,
  configure: str,
  *,
  extra_inputs: tuple[Package, ...] = (),
  env: Map[str, Text] | None = None,
  build: str = 'make -j16',
  install: str = 'make install',
  check: str | None = None,
) -> Package:
  return Package(
    name=name,
    version=version,
    source=origin(
      name=f'{name}-{version}.tar.xz',
      url=f'https://mirrors.kernel.org/gnu/{name}/{name}-{version}.tar.xz',
      sha256=sha256,
    ),
    builder=bootstrap_binaries,
    build_system=trivial_build_system,
    inputs=_STAGE1_INPUTS + extra_inputs,
    env=env or Map(),
    phases=Phases.of(
      Phase('unpack', (Shell(UNPACK_SCRIPT),)),
      Phase('configure', (Shell(Text(configure)),)),
      Phase('build', (Shell(Text(build)),)),
      Phase('install', (Shell(Text(install)),)),
      Phase('check', (Shell(Text(check or f'"$out/bin/{name}" --version | head -1')),)),
    ),
  )


# The seed has no find, and the kernel's header staging uses find.  M4 and
# Bison are required by glibc's configure.
findutils_stage1 = _simple_stage1(
  'findutils',
  '4.10.0',
  '1xd4y24qfsdfp3ndz7d5j49lkhbhpzgr13wrvsmx4izjgyvf11qk',
  './configure --prefix="$out" --localstatedir="$TMPDIR/var" --disable-nls',
)

m4_stage1 = _simple_stage1(
  'm4',
  '1.4.19',
  '15mghcksh11saylpm86h1zkz4in0rbi0pk8i6nqxkdikdmfdxbk3',
  './configure --prefix="$out" --disable-nls',
)

bison_stage1 = _simple_stage1(
  'bison',
  '3.8.2',
  '1wjvbbzrr16k1jlby3l436an3kvv492h08arbnf0gwgprha05flv',
  './configure --prefix="$out" --disable-nls',
  extra_inputs=(m4_stage1,),
  env=Map.of(
    CPPFLAGS=Text(
      '-D_GNU_SOURCE -DO_BINARY=0 -DO_TEXT=0 '
      '-DGNULIB_defined_F_DUPFD_CLOEXEC=0 '
      '-Dposix_spawn_file_actions_addchdir='
      'posix_spawn_file_actions_addchdir_np'
    ),
  ),
  build='make -j16 PERL=true MAKEINFO=true',
  install='make install PERL=true MAKEINFO=true',
)

linux_headers = Package(
  name='linux-headers',
  version='6.6.30',
  source=origin(
    name='linux-6.6.30.tar.xz',
    url='https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.6.30.tar.xz',
    sha256='1ilwmgpgvddwkd9nx5999cb6z18scjyq7jklid26k1hg7f35nsmn',
  ),
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=_STAGE1_INPUTS + (findutils_stage1,),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'build',
      (
        Shell(
          Text(
            'make -j16 headers\n' 'mkdir -p "$out"\n' 'cp -a usr/include "$out/include"'
          )
        ),
      ),
    ),
    Phase(
      'check',
      (
        Shell(
          Text(
            'test -f "$out/include/linux/types.h" && '
            'test -f "$out/include/asm/unistd.h"'
          )
        ),
      ),
    ),
  ),
  synopsis='Linux 6.6 UAPI headers',
  description='Kernel headers exported for the modern glibc sysroot.',
)

glibc = Package(
  name='glibc',
  version='2.41',
  source=origin(
    name='glibc-2.41.tar.xz',
    url='https://mirrors.kernel.org/gnu/glibc/glibc-2.41.tar.xz',
    sha256='00g95047sshv0zxk9ja3mi7lzwi8wh8qx0nxngbvgmj5yli6p8m5',
  ),
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(
    *_STAGE1_INPUTS,
    linux_headers,
    python_3_11,
    m4_stage1,
    bison_stage1,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            r'''headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
if [ -z "$headers" ]; then
  echo "glibc needs linux-headers" >&2
  exit 1
fi
export CPPFLAGS="-I$headers/include"
mkdir build
cd build
../configure --prefix="$out" \
  --with-headers="$headers/include" \
  --enable-kernel=4.19 \
  --disable-werror --disable-profile --disable-nscd --without-selinux \
  --build=x86_64-pc-linux-gnu --host=x86_64-pc-linux-gnu'''
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('make -j16')),)),
    Phase('install', (Shell(Text('make install')),)),
    Phase(
      'normalize-archives',
      (
        Shell(
          Text(
            'for archive in "$out"/lib/*.a; do\n'
            '  [ -e "$archive" ] || continue\n'
            '  case $(head -c 8 "$archive") in\n'
            '    "!<arch>"*) ranlib -D "$archive" ;;\n'
            '  esac\n'
            'done'
          )
        ),
      ),
    ),
    Phase(
      'check',
      (
        Shell(
          Text(
            'test -e "$out/lib/libc.so.6" && '
            '"$out/lib/ld-linux-x86-64.so.2" --version | grep -q 2.41'
          )
        ),
      ),
    ),
  ),
  synopsis='GNU C Library 2.41',
  description='Modern glibc built from the seed toolchain.',
)

_gcc_modern_script = r'''#!/bin/bash
exec "@GCC@/bin/x86_64-pc-linux-gnu-gcc-12.5.0" \
  "$@" \
  -I"@GLIBC@/include" -I"@HEADERS@/include" \
  -B"@GLIBC@/lib" -L"@GLIBC@/lib" \
  -Wl,-rpath,"@GLIBC@/lib" \
  -Wl,-dynamic-linker,"@GLIBC@/lib/ld-linux-x86-64.so.2"'''

gcc_modern = Package(
  name='gcc-modern',
  version='12.5.0',
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(bootstrap_binaries, gcc_12, glibc, linux_headers, binutils_2_42),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0=//p')
bash_path=$(command -v bash)
if [ -z "$glibc" ] || [ -z "$headers" ] || [ -z "$gcc" ]; then
  echo "gcc-modern needs glibc, linux-headers, and gcc-12" >&2
  exit 1
fi
mkdir -p "$out/bin"
cat > "$out/bin/gcc" <<'GCC_SCRIPT'
'''
            + _gcc_modern_script
            + r'''
GCC_SCRIPT
sed -i \
  -e "1s|^#!.*|#!$bash_path|" \
  -e "s|@GLIBC@|$glibc|g" \
  -e "s|@HEADERS@|$headers|g" \
  -e "s|@GCC@|$gcc|g" \
  "$out/bin/gcc"
chmod +x "$out/bin/gcc"
ln -s gcc "$out/bin/cc"'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/gcc" --version | head -1')),)),
  ),
  synopsis='GCC 12 wrapper targeting glibc 2.41',
  description='Stage-1 compiler wrapper for the modern glibc sysroot.',
)

__all__ = [
  'bison_stage1',
  'findutils_stage1',
  'gcc_modern',
  'glibc',
  'linux_headers',
  'm4_stage1',
]
