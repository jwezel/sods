'''Stage-2 toolchain: modern glibc and a C compiler targeting it.

These packages build on the immutable seed chain.  ``glibc`` 2.41 is built
with seed gcc-12, binutils 2.42, the pure m4/bison/findutils packages here,
and Linux 6.6 headers.  ``gcc_modern`` wraps the seed gcc-12 so generated
programs link that glibc instead of the 2018 bootstrap sysroot.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.bootstrap import (
  bootstrap_binaries,
  bootstrap_binutils,
  bootstrap_glibc,
)
from sods.pkgs.buildsystems import STRIP_SCRIPT, UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.commencement import (
  bootstrap_sysroot,
  build_utils,
  gcc_12,
  gcc_5,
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
    findutils_stage1,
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
    Phase('strip', (Shell(STRIP_SCRIPT),)),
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

modern_sysroot = Package(
  name='modern-sysroot',
  version='0',
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(bootstrap_binaries, glibc, linux_headers, gcc_12),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
if [ -z "$glibc" ] || [ -z "$headers" ]; then exit 1; fi
mkdir -p "$out/usr/include" "$out/usr/lib" "$out/lib64"
cp -a "$glibc/include/." "$out/usr/include/"
chmod -R u+w "$out/usr/include"
cp -a "$headers/include/." "$out/usr/include/"
chmod -R u+w "$out/usr/include"
cp -a "$glibc/lib/." "$out/usr/lib/"
chmod -R u+w "$out/usr/lib"
for script in $(grep -Il "$glibc/lib" "$out"/usr/lib/*.so 2>/dev/null); do
  sed -i "s|$glibc/lib|/usr/lib|g" "$script"
done
ln -s ../usr/lib/ld-linux-x86-64.so.2 "$out/lib64/ld-linux-x86-64.so.2"''')
        ),
      ),
    ),
    Phase('check', (Shell(Text('test -f "$out/usr/lib/libc.so.6"')),)),
  ),
  synopsis='glibc 2.41 and Linux headers sysroot',
  description='Target sysroot for the stage-2 GCC build.',
)

gxx_bridge = Package(
  name='gxx-bridge',
  version='5.5.0',
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(bootstrap_binaries, gcc_5),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(Text(r'''gcc5=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-5.5.0=//p')
bash_path=$(command -v bash)
mkdir -p "$out/bin"
cat > "$out/bin/g++" <<EOF
#!$bash_path
exec "$gcc5/bin/g++" "\$@" -L"$gcc5/lib64" -lstdc++
EOF
chmod +x "$out/bin/g++"
ln -s g++ "$out/bin/c++"''')),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/g++" --version | head -1')),)),
  ),
  synopsis='g++ 5.5 bridge for GCC build tools',
  description='Adds the static libstdc++ path missing from the seed g++.',
)

gcc_stage2 = Package(
  name='gcc',
  version='12.5.0-stage2',
  source=gcc_12.source,
  sources=gcc_12.sources,
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(
    bootstrap_binaries,
    binutils_2_42,
    bootstrap_binutils,
    bootstrap_sysroot,
    bootstrap_glibc,
    glibc,
    gcc_12,
    gxx_bridge,
    gcc_5,
    gnu_make,
    build_utils,
    modern_sysroot,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'prerequisites',
      (
        Shell(Text(r'''gmp=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^gmp=//p')
mpfr=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^mpfr=//p')
mpc=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^mpc=//p')
if [ -z "$gmp" ] || [ -z "$mpfr" ] || [ -z "$mpc" ]; then exit 1; fi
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
            r'''sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^modern-sysroot-0=//p')
gxx=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gxx-bridge-5.5.0=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
if [ -z "$sysroot" ] || [ -z "$gxx" ] || [ -z "$glibc" ]; then exit 1; fi
export CXX="$gxx/bin/g++"
./configure --prefix="$out" \
  --enable-languages=c --disable-bootstrap --disable-multilib --disable-nls \
  --without-isl --without-cloog --disable-libssp --disable-libgomp \
  --disable-libatomic --disable-libquadmath --disable-lto \
  --enable-checking=release \
  --with-native-system-header-dir=/usr/include \
  --with-sysroot="$sysroot"'''
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('make -j16 all-gcc all-target-libgcc')),)),
    Phase('install', (Shell(Text('make install-gcc install-target-libgcc')),)),
    Phase(
      'check',
      (Shell(Text('"$out/bin/gcc" --version | head -1')),),
    ),
  ),
  synopsis='GCC 12.5 built against glibc 2.41',
  description='Stage-2 compiler whose default links target glibc 2.41.',
)

binutils_stage2 = Package(
  name='binutils',
  version='2.42-stage2',
  source=binutils_2_42.source,
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(
    bootstrap_binaries,
    binutils_2_42,
    gcc_stage2,
    glibc,
    gnu_make,
    build_utils,
    modern_sysroot,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
if [ -z "$gcc" ] || [ -z "$glibc" ]; then exit 1; fi
CC="$gcc/bin/gcc" LDFLAGS="-Wl,-rpath,$glibc/lib -Wl,-dynamic-linker,$glibc/lib/ld-linux-x86-64.so.2" ./configure --prefix="$out" \
  --disable-nls --disable-werror --disable-gdb --disable-gdbserver \
  --disable-sim --disable-readline --disable-gprofng --disable-doc'''
          )
        ),
      ),
    ),
    Phase(
      'build',
      (Shell(Text('make MAKEINFO=true -j16 all-binutils all-gas all-ld')),),
    ),
    Phase(
      'install',
      (Shell(Text('make MAKEINFO=true install-binutils install-gas install-ld')),),
    ),
    Phase(
      'check',
      (
        Shell(
          Text(
            '"$out/bin/as" --version | grep -q "2.42" && '
            '"$out/bin/ld" --version | grep -q "2.42"'
          )
        ),
      ),
    ),
  ),
  synopsis='Binutils 2.42 built with stage-2 GCC',
  description='Assembler and linker linked against glibc 2.41.',
)

glibc_stage2 = Package(
  name='glibc',
  version='2.41-stage2',
  source=glibc.source,
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(
    bootstrap_binaries,
    gcc_stage2,
    binutils_2_42,
    linux_headers,
    python_3_11,
    m4_stage1,
    bison_stage1,
    build_utils,
    findutils_stage1,
    glibc,
    gnu_make,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
if [ -z "$gcc" ] || [ -z "$headers" ]; then exit 1; fi
export CPPFLAGS="-I$headers/include"
mkdir build
cd build
CC="$gcc/bin/gcc" ../configure --prefix="$out" \
  --with-headers="$headers/include" --enable-kernel=4.19 \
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
  synopsis='Glibc 2.41 built with stage-2 GCC',
  description='Self-hosted glibc rebuilt by the stage-2 compiler.',
)

cc_glibc = Package(
  name='cc-glibc',
  version='12.5.0',
  builder=bootstrap_binaries,
  build_system=trivial_build_system,
  inputs=(bootstrap_binaries, gcc_stage2, glibc),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
bash_path=$(command -v bash)
mkdir -p "$out/bin"
cat > "$out/bin/cc" <<EOF
#!$bash_path
for arg in "\$@"; do
  case "\$arg" in
    -c|-S|-E|-M|-MM) exec "$gcc/bin/gcc" "\$@" ;;
  esac
done
exec "$gcc/bin/gcc" "\$@" -Wl,-rpath,$glibc/lib -Wl,-dynamic-linker,$glibc/lib/ld-linux-x86-64.so.2
EOF
chmod +x "$out/bin/cc"'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/cc" --version | head -1')),)),
  ),
  synopsis='Target C driver for glibc 2.41',
  description='Wraps the stage-2 GCC with the store runtime paths.',
)

__all__ = [
  'bison_stage1',
  'findutils_stage1',
  'binutils_stage2',
  'cc_glibc',
  'gcc_stage2',
  'glibc',
  'glibc_stage2',
  'gxx_bridge',
  'linux_headers',
  'm4_stage1',
  'modern_sysroot',
]
