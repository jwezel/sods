'''The first source-built tools in the bootstrap chain.

`gnu_make` is built with the Guix bootstrap GCC and binutils.  It is the make
that the later source packages (gcc-4.9 and on) will use.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.bootstrap import (
  bootstrap_binaries,
  bootstrap_binutils,
  bootstrap_gcc,
  bootstrap_glibc,
  bootstrap_linux_headers,
)
from sods.pkgs.buildsystems import UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell


def _phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            './configure --prefix="$out" --without-guile --disable-nls '
            '--disable-dependency-tracking'
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('./build.sh')),)),
    Phase('install', (Shell(Text('./make install')),)),
    Phase(
      'check',
      (Shell(Text('"$out/bin/make" --version | grep -q "GNU Make 4.4.1"')),),
    ),
  )


gnu_make = Package(
  name='gnu-make',
  version='4.4.1',
  source=origin(
    name='make-4.4.1.tar.gz',
    url='https://ftp.gnu.org/gnu/make/make-4.4.1.tar.gz',
    sha256='1cwgcmwdn7gqn5da2ia91gkyiqs9birr10sy5ykpkaxzcwfzn5nx',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    bootstrap_gcc,
    bootstrap_glibc,
    bootstrap_linux_headers,
  ),
  phases=_phases(),
  synopsis='GNU Make built with the bootstrap toolchain',
  description='First source-built tool of the gcc-4.9 → Python chain.',
)

__all__ = ['gnu_make']


bootstrap_sysroot = Package(
  name='bootstrap-sysroot',
  version='0',
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_glibc,
    bootstrap_linux_headers,
  ),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-glibc=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-linux-headers=//p')
if [ -z "$glibc" ] || [ -z "$headers" ]; then
  echo "bootstrap-sysroot needs glibc and Linux headers" >&2
  exit 1
fi
mkdir -p "$out/usr/include" "$out/usr/lib"
cp -a "$glibc/include/." "$out/usr/include/"
chmod -R u+w "$out/usr/include"
cp -a "$headers/include/." "$out/usr/include/"
cp -a "$glibc/lib/." "$out/usr/lib/"'''
          )
        ),
      ),
    ),
    Phase(
      'check',
      (
        Shell(
          Text(
            'test -f "$out/usr/include/stdio.h" && '
            'test -f "$out/usr/include/linux/types.h" && '
            'test -f "$out/usr/lib/libc.so.6"'
          )
        ),
      ),
    ),
  ),
  synopsis='Merged glibc and Linux header sysroot',
  description='Target sysroot used to build gcc-4.9 from the bootstrap seed.',
)


build_utils = Package(
  name='sods-build-utils',
  version='1',
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(bootstrap_binaries,),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(Text(r'''mkdir -p "$out/bin"
cat > "$out/bin/cmp" <<'CMP'
#!/bin/sh
silent=0
if [ "$1" = "-s" ]; then
  silent=1
  shift
fi
if [ "$#" -ne 2 ]; then
  exit 2
fi
a=$(sha256sum "$1" | cut -d' ' -f1)
b=$(sha256sum "$2" | cut -d' ' -f1)
if [ "$a" = "$b" ]; then
  exit 0
fi
if [ "$silent" = 0 ]; then
  echo "cmp: $1 and $2 differ" >&2
fi
exit 1
CMP
chmod +x "$out/bin/cmp"''')),
      ),
    ),
    Phase('check', (Shell(Text('test -x "$out/bin/cmp"')),)),
  ),
  synopsis='Small build helpers missing from the static seed',
  description='A cmp shim used by GCC install scripts.',
)


_GCC_SOURCE = origin(
  name='gcc-4.9.4.tar.bz2',
  url='https://ftp.gnu.org/gnu/gcc/gcc-4.9.4/gcc-4.9.4.tar.bz2',
  sha256='14l06m7nvcvb0igkbip58x59w3nq6315k6jcz3wr9ch1rn9d44bc',
)

_GCC_PREREQUISITES = (
  origin(
    name='gmp',
    url='https://ftp.gnu.org/gnu/gmp/gmp-4.3.2.tar.bz2',
    sha256='0x8prpqi9amfcmi7r4zrza609ai9529pjaq0h4aw51i867064qck',
  ),
  origin(
    name='mpfr',
    url='https://ftp.gnu.org/gnu/mpfr/mpfr-2.4.2.tar.bz2',
    sha256='1fpjphja2ridy1wfc53mcbavj4axl28ibvnawj1217flm045mry7',
  ),
  origin(
    name='mpc',
    url='https://gcc.gnu.org/pub/gcc/infrastructure/mpc-0.8.1.tar.gz',
    sha256='1r73zqw8lnf0bkfsxn0znbwbfyacg94pd0l4aaixh7r5awvn0r76',
  ),
)


def _gcc_phases(version: str = '4.9.4', gcc5: bool = False) -> Phases:
  configure_prefix = ''
  if gcc5:
    configure_prefix = r'''gcc49=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc=//p')
bootstrap_gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-gcc=//p')
if [ -z "$gcc49" ] || [ -z "$bootstrap_gcc" ]; then
  echo "gcc needs gcc-4.9 and the bootstrap g++" >&2
  exit 1
fi
CC="$gcc49/bin/gcc" CXX="$bootstrap_gcc/bin/g++" \
'''
  build = 'make -j16 all-gcc all-target-libgcc' if gcc5 else 'make -j16'
  install = 'make install-gcc install-target-libgcc' if gcc5 else 'make install'
  check = (
    'mkdir -p "$NIX_BUILD_TOP/check"\n'
    'cd "$NIX_BUILD_TOP/check"\n'
    f"printf '#include <stdio.h>\\nint main(void)"
    f'{{ puts("{version}"); return 0; }}\\n\' > hello.c\n'
    '"$out/bin/gcc" hello.c -o hello\n'
    f'test "$(./hello)" = {version}\n'
    f'"$out/bin/gcc" --version | grep -q "{version}"'
  )
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'prerequisites',
      (
        Shell(Text(r'''gmp=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^gmp=//p')
mpfr=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^mpfr=//p')
mpc=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^mpc=//p')
if [ -z "$gmp" ] || [ -z "$mpfr" ] || [ -z "$mpc" ]; then
  echo "gcc needs gmp, mpfr, and mpc sources" >&2
  exit 1
fi
mkdir -p gmp mpfr mpc
tar xf "$gmp" --strip-components=1 -C gmp
tar xf "$mpfr" --strip-components=1 -C mpfr
tar xf "$mpc" --strip-components=1 -C mpc''')),
      ),
    ),
    Phase(
      'configure',
      (
        Shell(
          Text(
            configure_prefix
            + r'''sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-sysroot=//p')
if [ -z "$sysroot" ]; then
  echo "gcc needs bootstrap-sysroot" >&2
  exit 1
fi
export LIBRARY_PATH="$sysroot/usr/lib"
export C_INCLUDE_PATH="$sysroot/usr/include"
CXXFLAGS='-g -fpermissive' \
CFLAGS_FOR_TARGET="-g -O2 -B$sysroot/usr/lib -L$sysroot/usr/lib" \
CXXFLAGS_FOR_TARGET="-g -O2 -fpermissive -B$sysroot/usr/lib -L$sysroot/usr/lib" \
./configure --prefix="$out" \
  --enable-languages=c \
  --disable-bootstrap \
  --disable-multilib \
  --disable-nls \
  --without-isl \
  --without-cloog \
  --disable-libssp \
  --disable-libgomp \
  --disable-libatomic \
  --disable-libquadmath \
  --disable-lto \
  --enable-checking=release \
  --with-native-system-header-dir="$sysroot/usr/include"'''
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text(build)),)),
    Phase('install', (Shell(Text(install)),)),
    Phase(
      'wrap',
      (
        Shell(
          Text(
            r'''sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-sysroot=//p')
bash_path=$(command -v bash)
for program in gcc g++; do
  if [ -e "$out/bin/$program" ]; then
    mv "$out/bin/$program" "$out/bin/.$program-real"
    {
      printf '#!%s\n' "$bash_path"
      printf 'exec %s' "$out/bin/.$program-real"
      printf ' -I%s/usr/include -B%s/usr/lib -L%s/usr/lib' "$sysroot" "$sysroot" "$sysroot"
      printf ' -Wl,-rpath,%s/usr/lib' "$sysroot"
      printf ' -Wl,-dynamic-linker,%s/usr/lib/ld-linux-x86-64.so.2' "$sysroot"
      printf ' "$@"\n'
    } > "$out/bin/$program"
    chmod +x "$out/bin/$program"
  fi
done'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text(check)),)),
  )


gcc_4_9 = Package(
  name='gcc',
  version='4.9.4',
  source=_GCC_SOURCE,
  sources=_GCC_PREREQUISITES,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    bootstrap_gcc,
    bootstrap_glibc,
    bootstrap_linux_headers,
    bootstrap_sysroot,
    build_utils,
    gnu_make,
  ),
  phases=_gcc_phases(),
  synopsis='GCC 4.9 built with the bootstrap toolchain',
  description='First C compiler built from source in the gcc → Python chain.',
)


_GCC5_SOURCE = origin(
  name='gcc-5.5.0.tar.xz',
  url='https://ftp.gnu.org/gnu/gcc/gcc-5.5.0/gcc-5.5.0.tar.xz',
  sha256='11zd1hgzkli3b2v70qsm2hyqppngd4616qc96lmm9zl2kl9yl32k',
)


gcc_5 = Package(
  name='gcc',
  version='5.5.0',
  source=_GCC5_SOURCE,
  sources=_GCC_PREREQUISITES,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    gcc_4_9,
    bootstrap_gcc,
    bootstrap_sysroot,
    bootstrap_glibc,
    bootstrap_linux_headers,
    build_utils,
    gnu_make,
  ),
  phases=_gcc_phases('5.5.0', gcc5=True),
  synopsis='GCC 5.5 built with gcc-4.9',
  description='Second compiler in the gcc → Python chain.',
)


__all__ = [
  'bootstrap_sysroot',
  'build_utils',
  'gcc_4_9',
  'gcc_5',
  'gnu_make',
]
