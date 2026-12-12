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
    url='https://mirrors.kernel.org/gnu/make/make-4.4.1.tar.gz',
    urls=('https://ftp.gnu.org/gnu/make/make-4.4.1.tar.gz',),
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
  url='https://mirrors.kernel.org/gnu/gcc/gcc-4.9.4/gcc-4.9.4.tar.bz2',
  urls=('https://ftp.gnu.org/gnu/gcc/gcc-4.9.4/gcc-4.9.4.tar.bz2',),
  sha256='14l06m7nvcvb0igkbip58x59w3nq6315k6jcz3wr9ch1rn9d44bc',
)

_GCC_PREREQUISITES = (
  origin(
    name='gmp',
    url='https://mirrors.kernel.org/gnu/gmp/gmp-4.3.2.tar.bz2',
    urls=('https://ftp.gnu.org/gnu/gmp/gmp-4.3.2.tar.bz2',),
    sha256='0x8prpqi9amfcmi7r4zrza609ai9529pjaq0h4aw51i867064qck',
  ),
  origin(
    name='mpfr',
    url='https://mirrors.kernel.org/gnu/mpfr/mpfr-2.4.2.tar.bz2',
    urls=('https://ftp.gnu.org/gnu/mpfr/mpfr-2.4.2.tar.bz2',),
    sha256='1fpjphja2ridy1wfc53mcbavj4axl28ibvnawj1217flm045mry7',
  ),
  origin(
    name='mpc',
    url='https://mirrors.kernel.org/gnu/mpc/mpc-0.8.1.tar.gz',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpc-0.8.1.tar.gz',),
    sha256='1r73zqw8lnf0bkfsxn0znbwbfyacg94pd0l4aaixh7r5awvn0r76',
  ),
)


def _gcc_phases(
  version: str = '4.9.4',
  gcc5: bool = False,
  cc_source: str = 'gcc',
  cxx_source: str = 'bootstrap-gcc',
  languages: str = 'c',
) -> Phases:
  configure_prefix = ''
  if gcc5:
    if not cc_source or not cxx_source:
      raise ValueError('gcc needs C and C++ source names')
    configure_prefix = (
      'gcc_cc=$(printf \'%s\\n\' "$SODS_INPUTS" | '
      f"sed -n 's/^{cc_source}=//p')\n"
      f'gcc_cxx=$(printf \'%s\\n\' "$SODS_INPUTS" | '
      f"sed -n 's/^{cxx_source}=//p')\n"
      'if [ -z "$gcc_cc" ] || [ -z "$gcc_cxx" ]; then\n'
      '  echo "gcc needs a C and C++ compiler" >&2\n'
      '  exit 1\n'
      'fi\n'
      'export CC="$gcc_cc/bin/gcc"\n'
      'export CXX="$gcc_cxx/bin/g++"\n'
    )
  if gcc5:
    targets = ['all-gcc', 'all-target-libgcc']
    if 'c++' in languages:
      targets.append('all-target-libstdc++-v3')
    build = 'make -j16 ' + ' '.join(targets)
    install = 'make ' + ' '.join(
      target.replace('all-', 'install-') for target in targets
    )
  else:
    build = 'make -j16'
    install = 'make install'
  post_configure = ''
  if gcc5 and cxx_source.startswith('gcc-'):
    post_configure = "\nsed -i 's/-static-libstdc++ -static-libgcc//g' Makefile"
  check = (
    'mkdir -p "$NIX_BUILD_TOP/check"\n'
    'cd "$NIX_BUILD_TOP/check"\n'
    f"printf '#include <stdio.h>\\nint main(void)"
    f'{{ puts("{version}"); return 0; }}\\n\' > hello.c\n'
    '"$out/bin/gcc" hello.c -o hello\n'
    f'test "$(./hello)" = {version}\n'
    f'"$out/bin/gcc" --version | grep -q "{version}"'
  )
  if 'c++' in languages:
    check += (
      '\nprintf \'#include <cstdio>\\nint main(){ std::puts("gcc5cxx"); return 0; }\\n\' > hello.cc\n'
      '"$out/bin/g++" hello.cc -o hello-cxx\n'
      'test "$(LD_LIBRARY_PATH="$out/lib64" ./hello-cxx)" = gcc5cxx'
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
CFLAGS_FOR_TARGET="-g -O2 -B$sysroot/usr/lib -L$sysroot/usr/lib -Wl,-rpath,$sysroot/usr/lib -Wl,-dynamic-linker,$sysroot/usr/lib/ld-linux-x86-64.so.2" \
CXXFLAGS_FOR_TARGET="-g -O2 -fpermissive -B$sysroot/usr/lib -L$sysroot/usr/lib -Wl,-rpath,$sysroot/usr/lib -Wl,-dynamic-linker,$sysroot/usr/lib/ld-linux-x86-64.so.2" \
./configure --prefix="$out" \
  --enable-languages='''
            + languages
            + r''' \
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
            + post_configure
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
      printf ' -B%s/lib64 -L%s/lib64' "$out" "$out"
      printf ' -I%s/usr/include -B%s/usr/lib -L%s/usr/lib' "$sysroot" "$sysroot" "$sysroot"
      printf ' -Wl,-rpath,%s/usr/lib' "$sysroot"
      printf ' -Wl,-dynamic-linker,%s/usr/lib/ld-linux-x86-64.so.2' "$sysroot"
      if [ "$program" = g++ ]; then
        printf ' -Wl,-rpath,%s/lib64' "$out"
      fi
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
  url='https://mirrors.kernel.org/gnu/gcc/gcc-5.5.0/gcc-5.5.0.tar.xz',
  urls=('https://ftp.gnu.org/gnu/gcc/gcc-5.5.0/gcc-5.5.0.tar.xz',),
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
  phases=_gcc_phases('5.5.0', gcc5=True, cxx_source='bootstrap-gcc', languages='c,c++'),
  synopsis='GCC 5.5 built with gcc-4.9',
  description='Second compiler in the gcc → Python chain.',
)


_GCC7_SOURCE = origin(
  name='gcc-7.5.0.tar.xz',
  url='https://mirrors.kernel.org/gnu/gcc/gcc-7.5.0/gcc-7.5.0.tar.xz',
  urls=('https://ftp.gnu.org/gnu/gcc/gcc-7.5.0/gcc-7.5.0.tar.xz',),
  sha256='0qg6kqc5l72hpnj4vr6l0p69qav0rh4anlkk3y55540zy3klc6dq',
)

_GCC7_PREREQUISITES = (
  origin(
    name='gmp',
    url='https://mirrors.kernel.org/gnu/gmp/gmp-6.1.0.tar.bz2',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/gmp-6.1.0.tar.bz2',),
    sha256='1s3kddydvngqrpc6i1vbz39raya2jdcl042wi0ksbszgjjllk129',
  ),
  origin(
    name='mpfr',
    url='https://mirrors.kernel.org/gnu/mpfr/mpfr-3.1.4.tar.bz2',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpfr-3.1.4.tar.bz2',),
    sha256='0xbpgwwwqqnnx9jilxygs690qknhpv21hdhzb3nhf95drn03l46k',
  ),
  origin(
    name='mpc',
    url='https://mirrors.kernel.org/gnu/mpc/mpc-1.0.3.tar.gz',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpc-1.0.3.tar.gz',),
    sha256='1hzci2zrrd7v3g1jk35qindq05hbl0bhjcyyisq9z209xb3fqzb1',
  ),
)


gcc_7 = Package(
  name='gcc',
  version='7.5.0',
  source=_GCC7_SOURCE,
  sources=_GCC7_PREREQUISITES,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    gcc_5,
    bootstrap_sysroot,
    bootstrap_glibc,
    bootstrap_linux_headers,
    build_utils,
    gnu_make,
  ),
  phases=_gcc_phases('7.5.0', gcc5=True, cc_source='gcc-5.5.0', cxx_source='gcc-5.5.0'),
  synopsis='GCC 7.5 built with gcc-5',
  description='Third compiler in the gcc → Python chain.',
)


_GCC10_SOURCE = origin(
  name='gcc-10.5.0.tar.xz',
  url='https://mirrors.kernel.org/gnu/gcc/gcc-10.5.0/gcc-10.5.0.tar.xz',
  urls=('https://ftp.gnu.org/gnu/gcc/gcc-10.5.0/gcc-10.5.0.tar.xz',),
  sha256='1h87lcfaga0ydsf4pkhwlnjr8mky5ix8npbv6iy3jvzlzm1ra415',
)

_GCC10_PREREQUISITES = (
  origin(
    name='gmp',
    url='https://mirrors.kernel.org/gnu/gmp/gmp-6.1.0.tar.bz2',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/gmp-6.1.0.tar.bz2',),
    sha256='1s3kddydvngqrpc6i1vbz39raya2jdcl042wi0ksbszgjjllk129',
  ),
  origin(
    name='mpfr',
    url='https://mirrors.kernel.org/gnu/mpfr/mpfr-3.1.6.tar.bz2',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpfr-3.1.6.tar.bz2',),
    sha256='0s20x7h7n24rr21ng2a1ix7bpfr5cxxhgj3q1s19xdxbh0nlnkyg',
  ),
  origin(
    name='mpc',
    url='https://mirrors.kernel.org/gnu/mpc/mpc-1.0.3.tar.gz',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpc-1.0.3.tar.gz',),
    sha256='1hzci2zrrd7v3g1jk35qindq05hbl0bhjcyyisq9z209xb3fqzb1',
  ),
)


gcc_10 = Package(
  name='gcc',
  version='10.5.0',
  source=_GCC10_SOURCE,
  sources=_GCC10_PREREQUISITES,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    gcc_7,
    gcc_5,
    bootstrap_sysroot,
    bootstrap_glibc,
    bootstrap_linux_headers,
    build_utils,
    gnu_make,
  ),
  phases=_gcc_phases(
    '10.5.0',
    gcc5=True,
    cc_source='gcc-7.5.0',
    cxx_source='gcc-5.5.0',
  ),
  synopsis='GCC 10.5 built with gcc-7',
  description='Fourth compiler in the gcc → Python chain.',
)


_GCC12_SOURCE = origin(
  name='gcc-12.5.0.tar.xz',
  url='https://mirrors.kernel.org/gnu/gcc/gcc-12.5.0/gcc-12.5.0.tar.xz',
  urls=('https://ftp.gnu.org/gnu/gcc/gcc-12.5.0/gcc-12.5.0.tar.xz',),
  sha256='1cv282mipca0s9f64c3vza7a1hd4q54lvcdmqmk5wq841wykgkbi',
)

_GCC12_PREREQUISITES = (
  origin(
    name='gmp',
    url='https://mirrors.kernel.org/gnu/gmp/gmp-6.2.1.tar.bz2',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/gmp-6.2.1.tar.bz2',),
    sha256='0z2ddfiwgi0xbf65z4fg4hqqzlhv0cc6hdcswf3c6n21xdmk5sga',
  ),
  origin(
    name='mpfr',
    url='https://mirrors.kernel.org/gnu/mpfr/mpfr-4.1.0.tar.bz2',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpfr-4.1.0.tar.bz2',),
    sha256='09n91qgpyghksrzjh19dq2ab1wlgzk9zx2d2by09fnnx63ad5kpy',
  ),
  origin(
    name='mpc',
    url='https://mirrors.kernel.org/gnu/mpc/mpc-1.2.1.tar.gz',
    urls=('https://gcc.gnu.org/pub/gcc/infrastructure/mpc-1.2.1.tar.gz',),
    sha256='0n846hqfqvmsmim7qdlms0qr86f1hck19p12nq3g3z2x74n3sl0p',
  ),
)


gcc_12 = Package(
  name='gcc',
  version='12.5.0',
  source=_GCC12_SOURCE,
  sources=_GCC12_PREREQUISITES,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    gcc_10,
    gcc_5,
    bootstrap_sysroot,
    bootstrap_glibc,
    bootstrap_linux_headers,
    build_utils,
    gnu_make,
  ),
  phases=_gcc_phases(
    '12.5.0',
    gcc5=True,
    cc_source='gcc-10.5.0',
    cxx_source='gcc-5.5.0',
  ),
  synopsis='GCC 12.5 built with gcc-10',
  description='Fifth compiler in the gcc → Python chain.',
)


_PYTHON_SOURCE = origin(
  name='Python-3.11.9.tar.xz',
  url='https://www.python.org/ftp/python/3.11.9/Python-3.11.9.tar.xz',
  sha256='11svljymlyx5rmcxmjvak0g3s2inv43491kc2a8hclgw4djqj7lv',
)


def _python_phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(r'''gcc12=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0=//p')
if [ -z "$gcc12" ]; then
  echo "python needs gcc-12" >&2
  exit 1
fi
export CC="$gcc12/bin/gcc"
export CFLAGS='-O2'
./configure --prefix="$out" --with-ensurepip=no --disable-test-modules''')
        ),
      ),
    ),
    Phase('build', (Shell(Text('make -j16')),)),
    Phase('install', (Shell(Text('make install')),)),
    Phase(
      'check',
      (
        Shell(
          Text(
            "\"$out/bin/python3\" -c 'print(2+2)' | grep -q '^4$'\n"
            '"$out/bin/python3" -c \'import sys, math, struct; '
            'assert sys.version_info[:2] == (3, 11); '
            'assert math.sqrt(16) == 4; '
            'assert struct.calcsize("P") == 8\''
          )
        ),
      ),
    ),
  )


python_3_11 = Package(
  name='python',
  version='3.11.9',
  source=_PYTHON_SOURCE,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    gcc_12,
    bootstrap_sysroot,
    bootstrap_glibc,
    bootstrap_linux_headers,
    build_utils,
    gnu_make,
  ),
  phases=_python_phases(),
  synopsis='Python 3.11 built with gcc-12',
  description='Python interpreter built from source on the bootstrap chain.',
)


__all__ = [
  'bootstrap_sysroot',
  'build_utils',
  'gcc_4_9',
  'gcc_5',
  'gcc_7',
  'gcc_10',
  'gcc_12',
  'gnu_make',
  'python_3_11',
]
