'''Stage-3 toolchain: GCC built by stage-2 GCC, then glibc built by stage 3.

The stage-3 compiler is used as a host tool only; its own output is stripped
of debug info so build-machine paths do not leak into the store closure.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.base import (
  bash_pure,
  coreutils_pure,
  gawk_pure,
  grep_pure,
  gzip_pure,
  python_pure,
  sed_pure,
  tar_pure,
  xz_pure,
)
from sods.pkgs.bootstrap import (
  bootstrap_binaries,
  bootstrap_binutils,
  bootstrap_glibc,
)
from sods.pkgs.buildsystems import (
  STRIP_SCRIPT,
  UNPACK_SCRIPT,
  gnu_build_system as _gnu,
  trivial_build_system,
)
from sods.pkgs.commencement import (
  bootstrap_sysroot,
  build_utils,
  gcc_12,
  gcc_5,
  gnu_make,
)
from sods.pkgs.kernel import binutils_2_42
from sods.pkgs.modern import (
  binutils_stage2,
  bison_stage1,
  cc_glibc,
  gcc_stage2,
  glibc,
  gxx_bridge,
  linux_headers,
  m4_stage1,
  findutils_stage1,
  modern_sysroot,
)
from sods.pkgs.package import Package
from sods.pkgs.packages.diffutils import diffutils as _diffutils
from sods.pkgs.packages.file import file as _file
from sods.pkgs.phases import Phase, Phases, Shell

_TOOL_INPUTS = (
  bootstrap_binaries,
  binutils_2_42,
  cc_glibc,
  glibc,
  gnu_make,
  findutils_stage1,
)

diffutils_pure = _diffutils.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_TOOL_INPUTS,
  phases=_gnu.phases.skip('check').replace(
    'check', (Shell(Text('"$out/bin/diff" --version | head -1')),)
  ),
)

file_pure = _file.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_TOOL_INPUTS,
  phases=_gnu.phases.skip('check').replace(
    'check', (Shell(Text('"$out/bin/file" --version | head -1')),)
  ),
)

gcc_stage2_cxx = Package(
  name='gcc',
  version='12.5.0-stage2-cxx',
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
    diffutils_pure,
    file_pure,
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
gcc5=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-5.5.0=//p')
bootstrap=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-sysroot-0=//p')
if [ -z "$sysroot" ] || [ -z "$gxx" ] || [ -z "$glibc" ]; then exit 1; fi
export CXX="$gxx/bin/g++"
export LDFLAGS="-Wl,-rpath,$gcc5/lib64 -Wl,-dynamic-linker,$bootstrap/usr/lib/ld-linux-x86-64.so.2"
export CFLAGS_FOR_TARGET="-O2"
export CXXFLAGS_FOR_TARGET="-O2"
export LDFLAGS_FOR_TARGET="-Wl,-rpath,$glibc/lib -Wl,-dynamic-linker,$glibc/lib/ld-linux-x86-64.so.2"
./configure --prefix="$out" \
  --enable-languages=c,c++ --disable-bootstrap --disable-multilib --disable-nls \
  --without-isl --without-cloog --disable-libssp --disable-libgomp \
  --disable-libatomic --disable-libquadmath --disable-lto \
  --enable-checking=release \
  --with-native-system-header-dir=/usr/include \
  --with-sysroot="$sysroot"'''
          )
        ),
      ),
    ),
    Phase(
      'build',
      (
        Shell(
          Text(
            'make MAKEINFO=true -j16 all-gcc all-target-libgcc all-target-libstdc++-v3'
          )
        ),
      ),
    ),
    Phase(
      'install',
      (
        Shell(
          Text(
            'make MAKEINFO=true install-gcc install-target-libgcc install-target-libstdc++-v3'
          )
        ),
      ),
    ),
    Phase(
      'check',
      (
        Shell(
          Text('"$out/bin/g++" --version | head -1'),
        ),
      ),
    ),
  ),
  synopsis='GCC 12.5 with a C++ front end for stage-3 builds',
  description='Stage-2 GCC with libstdc++ so stage 3 has a compatible C++ host compiler.',
)

stage3_sysroot = Package(
  name='stage3-sysroot',
  version='0',
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    findutils_stage1,
    glibc,
    linux_headers,
  ),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
if [ -z "$glibc" ] || [ -z "$headers" ]; then exit 1; fi
mkdir -p "$out/usr/include" "$out/usr/lib" "$out/lib64"
cp -a "$glibc/include/." "$out/usr/include/"; chmod -R u+w "$out/usr/include"
cp -a "$headers/include/." "$out/usr/include/"; chmod -R u+w "$out/usr/include"
cp -a "$glibc/lib/." "$out/usr/lib/"; chmod -R u+w "$out/usr/lib"
for script in $(grep -Il "$glibc/lib" "$out"/usr/lib/*.so 2>/dev/null); do
  sed -i "s|$glibc/lib|/usr/lib|g" "$script"
done
ln -s ../usr/lib/ld-linux-x86-64.so.2 "$out/lib64/ld-linux-x86-64.so.2"''')
        ),
      ),
    ),
    Phase('check', (Shell(Text('test -f "$out/usr/lib/libc.so.6"')),)),
  ),
)

gcc_stage3 = Package(
  name='gcc',
  version='12.5.0-stage3',
  source=gcc_12.source,
  sources=gcc_12.sources,
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    gawk_pure,
    gzip_pure,
    xz_pure,
    tar_pure,
    findutils_stage1,
    binutils_stage2,
    gcc_stage2,
    gcc_stage2_cxx,
    glibc,
    linux_headers,
    stage3_sysroot,
    gnu_make,
    build_utils,
    bootstrap_binaries,
    diffutils_pure,
    file_pure,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'prerequisites',
      (
        Shell(Text(r'''gmp=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^gmp=//p')
mpfr=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^mpfr=//p')
mpc=$(printf '%s\n' "$SODS_SOURCES" | sed -n 's/^mpc=//p')
cxx=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2-cxx=//p')
if [ -z "$gmp" ] || [ -z "$mpfr" ] || [ -z "$mpc" ]; then exit 1; fi
mkdir -p gmp mpfr mpc
tar xf "$gmp" --strip-components=1 -C gmp
tar xf "$mpfr" --strip-components=1 -C mpfr
tar xf "$mpc" --strip-components=1 -C mpc
sed -i 's/printf ("0x%02x%s", result\[i\]/printf ("0x%02x%s", 0/' gcc/genchecksum.cc
grep -q 'printf ("0x%02x%s", 0' gcc/genchecksum.cc
mkdir -p "$out/lib64"
rm -f "$out"/lib64/libstdc++.so.6 "$out"/lib64/libstdc++.so.6.* "$out"/lib64/libgcc_s.so.1
cp -a "$cxx"/lib64/libstdc++.so.6* "$out/lib64/"
cp -a "$cxx"/lib64/libgcc_s.so.1 "$out/lib64/"
rm -f "$out"/lib64/libstdc++.so.6*-gdb.py
chmod -R u+w "$out/lib64"''')),
      ),
    ),
    Phase(
      'configure',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2=//p')
cxx=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2-cxx=//p')
sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^stage3-sysroot-0=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
binutils=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^binutils-2.42-stage2=//p')
if [ -z "$gcc" ] || [ -z "$cxx" ] || [ -z "$sysroot" ] || [ -z "$glibc" ]; then exit 1; fi
export PATH="$binutils/bin:$PATH"
export FILE=file DIFF=diff
bash_path=$(command -v bash)
mkdir -p build-tools
cat > build-tools/cc <<EOF
#!$bash_path
exec "$gcc/bin/gcc" "\$@" -Wl,-rpath,"$glibc/lib" -Wl,-dynamic-linker,"$glibc/lib/ld-linux-x86-64.so.2"
EOF
cat > build-tools/cxx <<EOF
#!$bash_path
exec "$cxx/bin/g++" "\$@" -Wl,-rpath,"$glibc/lib" -Wl,-dynamic-linker,"$glibc/lib/ld-linux-x86-64.so.2"
EOF
chmod +x build-tools/cc build-tools/cxx
export CC="$PWD/build-tools/cc"
export CXX="$PWD/build-tools/cxx"
export CC_FOR_BUILD="$PWD/build-tools/cc"
export CXX_FOR_BUILD="$PWD/build-tools/cxx"
export CFLAGS="-O2 -frandom-seed=0"
export CXXFLAGS="-O2 -frandom-seed=0"
export CFLAGS_FOR_BUILD="-O2 -frandom-seed=0"
export CXXFLAGS_FOR_BUILD="-O2 -frandom-seed=0"
export LDFLAGS="-Wl,-rpath,$out/lib64 -Wl,-rpath,$glibc/lib -Wl,-dynamic-linker,$glibc/lib/ld-linux-x86-64.so.2"
export LDFLAGS_FOR_BUILD="$LDFLAGS"
export CFLAGS_FOR_TARGET="-O2 -frandom-seed=0"
export CXXFLAGS_FOR_TARGET="-O2 -frandom-seed=0"
export LDFLAGS_FOR_TARGET="-Wl,-rpath,$glibc/lib -Wl,-dynamic-linker,$glibc/lib/ld-linux-x86-64.so.2"
./configure --prefix="$out" \
  --enable-languages=c --disable-bootstrap --disable-multilib --disable-nls \
  --without-static-standard-libraries \
  --without-isl --without-cloog --disable-libssp --disable-libgomp \
  --disable-libatomic --disable-libquadmath --disable-lto \
  --enable-checking=release \
  --with-native-system-header-dir=/usr/include \
  --with-sysroot="$sysroot"'''
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('make MAKEINFO=true -j16 all-gcc all-target-libgcc')),)),
    Phase(
      'install',
      (Shell(Text('make MAKEINFO=true install-gcc install-target-libgcc')),),
    ),
    Phase(
      'install-compiler-runtime',
      (
        Shell(
          Text(
            r'''cxx=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2-cxx=//p')
mkdir -p "$out/lib64"
rm -f "$out"/lib64/libstdc++.so.6 "$out"/lib64/libstdc++.so.6.* "$out"/lib64/libgcc_s.so.1
cp -a "$cxx"/lib64/libstdc++.so.6* "$out/lib64/"
cp -a "$cxx"/lib64/libgcc_s.so.1 "$out/lib64/"
rm -f "$out"/lib64/libstdc++.so.6*-gdb.py
chmod -R u+w "$out/lib64"'''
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
            "sysroot=$(printf '%s\\n' \"$SODS_INPUTS\" | sed -n 's/^stage3-sysroot-0=//p')\n"
            '"$out/bin/gcc" --version | head -1\n'
            'test "$("$out/bin/gcc" -print-sysroot)" = "$sysroot"'
          )
        ),
      ),
    ),
  ),
)

glibc_stage4 = Package(
  name='glibc',
  version='2.41-stage4',
  source=glibc.source,
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    gawk_pure,
    gzip_pure,
    xz_pure,
    tar_pure,
    findutils_stage1,
    binutils_stage2,
    gcc_stage3,
    stage3_sysroot,
    linux_headers,
    gnu_make,
    m4_stage1,
    bison_stage1,
    python_pure,
    diffutils_pure,
    file_pure,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage3=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
binutils=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^binutils-2.42-stage2=//p')
if [ -z "$gcc" ] || [ -z "$headers" ]; then exit 1; fi
export PATH="$binutils/bin:$PATH"
export FILE=file DIFF=diff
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
)

__all__ = ['gcc_stage3', 'glibc_stage4', 'stage3_sysroot']
