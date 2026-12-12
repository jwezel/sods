'''A source-built Linux kernel for the bootable image.

The kernel itself is compiled by the source-built gcc-12.  Its Kconfig and
host build tools (bison, flex, bc, find, libelf) still come from the host
toolchain; replacing those is follow-up work.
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
)
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell

binutils_2_42 = Package(
  name='binutils',
  version='2.42',
  source=origin(
    name='binutils-2.42.tar.xz',
    url='https://mirrors.kernel.org/gnu/binutils/binutils-2.42.tar.xz',
    urls=('https://ftp.gnu.org/gnu/binutils/binutils-2.42.tar.xz',),
    sha256='0058hngi16793aja9ih623mfr98dcarmf549nw38nxzwslgx9r7n',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    gcc_12,
    gnu_make,
    bootstrap_sysroot,
    build_utils,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            './configure --prefix="$out" --disable-nls --disable-werror '
            '--disable-gdb --disable-gdbserver --disable-sim --disable-readline '
            '--disable-gprofng --disable-doc'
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
  synopsis='GNU binutils 2.42 for the kernel assembler and linker',
)


def _host_tool_inputs(*extra: Package) -> tuple[Package, ...]:
  return (bootstrap_binaries, *extra)


bison = Package(
  name='bison',
  version='3.8.2',
  source=origin(
    name='bison-3.8.2.tar.xz',
    url='https://mirrors.kernel.org/gnu/bison/bison-3.8.2.tar.xz',
    urls=('https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz',),
    sha256='1wjvbbzrr16k1jlby3l436an3kvv492h08arbnf0gwgprha05flv',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=_host_tool_inputs(),
  env=Map.of(
    CC=Text('/usr/bin/gcc'),
    CPPFLAGS=Text(
      '-D_GNU_SOURCE -DO_BINARY=0 -DO_TEXT=0 '
      '-DGNULIB_defined_F_DUPFD_CLOEXEC=0 '
      '-Dposix_spawn_file_actions_addchdir='
      'posix_spawn_file_actions_addchdir_np'
    ),
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('configure', (Shell(Text('./configure --prefix="$out"')),)),
    Phase('build', (Shell(Text('make -j16')),)),
    Phase(
      'install',
      (
        Shell(
          Text(
            'mkdir -p "$out/bin" "$out/share/bison"\n'
            'cp src/bison "$out/bin/bison"\n'
            'chmod +x "$out/bin/bison"\n'
            'cp -a data/. "$out/share/bison/"'
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/bison" --version | grep -q "3.8.2"')),)),
  ),
  impure_host_toolchain=True,
  synopsis='GNU Bison for the kernel Kconfig build',
)


flex = Package(
  name='flex',
  version='2.6.4',
  source=origin(
    name='flex-2.6.4.tar.gz',
    url='https://github.com/westes/flex/releases/download/v2.6.4/flex-2.6.4.tar.gz',
    sha256='15g9bv236nzi665p9ggqjlfn4dwck5835vf0bbw2cz7h5c1swyp8',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=_host_tool_inputs(),
  env=Map.of(CC=Text('/usr/bin/gcc')),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('configure', (Shell(Text('./configure --prefix="$out"')),)),
    Phase('build', (Shell(Text('make -j16')),)),
    Phase('install', (Shell(Text('make install')),)),
    Phase('check', (Shell(Text('"$out/bin/flex" --version | grep -q "2.6.4"')),)),
  ),
  impure_host_toolchain=True,
  synopsis='Flex for the kernel Kconfig build',
)


bc = Package(
  name='bc',
  version='1.07.1',
  source=origin(
    name='bc-1.07.1.tar.gz',
    url='https://mirrors.kernel.org/gnu/bc/bc-1.07.1.tar.gz',
    urls=('https://ftp.gnu.org/gnu/bc/bc-1.07.1.tar.gz',),
    sha256='0amh9ik44jfg66csyvf4zz1l878c4755kjndq9j0270akflgrbb2',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=_host_tool_inputs(),
  env=Map.of(CC=Text('/usr/bin/gcc')),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'patch',
      (
        Shell(Text(r'''cat > bc/fix-libmath_h <<'FIX'
#!/bin/sh
awk 'NR==1 { first=$0; next } { lines[++n]=$0 } END {
  if (n == 0) { printf "{\"%s\",0}\n", first; exit }
  printf "{\"%s\",\n", first
  for (i = 1; i < n; i++) printf "\"%s\",\n", lines[i]
  printf "\"%s\",0}\n", lines[n]
}' libmath.h > libmath.tmp
mv libmath.tmp libmath.h
FIX
chmod +x bc/fix-libmath_h''')),
      ),
    ),
    Phase(
      'configure', (Shell(Text('./configure --prefix="$out" --without-readline')),)
    ),
    Phase(
      'build',
      (Shell(Text('make -C lib -j16\n' 'make -C bc -j16 bc\n' 'make -C dc -j16 dc')),),
    ),
    Phase(
      'install',
      (
        Shell(
          Text(
            'mkdir -p "$out/bin"\n'
            'cp bc/bc dc/dc "$out/bin/"\n'
            'chmod +x "$out/bin/bc" "$out/bin/dc"'
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text("echo '2+2' | \"$out/bin/bc\" | grep -q '^4$'")),)),
  ),
  impure_host_toolchain=True,
  synopsis='GNU bc for the kernel build',
)


findutils = Package(
  name='findutils',
  version='4.9.0',
  source=origin(
    name='findutils-4.9.0.tar.xz',
    url='https://mirrors.kernel.org/gnu/findutils/findutils-4.9.0.tar.xz',
    urls=('https://ftp.gnu.org/gnu/findutils/findutils-4.9.0.tar.xz',),
    sha256='1zk2sighc26bfdsm97bv7cd1cnvq7r4gll4zqpnp0rs3kp0bigx2',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=_host_tool_inputs(),
  env=Map.of(CC=Text('/usr/bin/gcc')),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('configure', (Shell(Text('./configure --prefix="$out" --disable-nls')),)),
    Phase('build', (Shell(Text('make MAKEINFO=true -j16')),)),
    Phase('install', (Shell(Text('make MAKEINFO=true install')),)),
    Phase('check', (Shell(Text('"$out/bin/find" --version | grep -q "4.9.0"')),)),
  ),
  impure_host_toolchain=True,
  synopsis='GNU findutils for the kernel build',
)


zlib = Package(
  name='zlib',
  version='1.3.1',
  source=origin(
    name='zlib-1.3.1.tar.gz',
    url='https://zlib.net/fossils/zlib-1.3.1.tar.gz',
    sha256='08yzf8xz0q7vxs8mnn74xmpxsrs6wy0aan55lpmpriysvyvv54ws',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=_host_tool_inputs(),
  env=Map.of(CC=Text('/usr/bin/gcc')),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('configure', (Shell(Text('./configure --prefix="$out"')),)),
    Phase('build', (Shell(Text('make -j16')),)),
    Phase('install', (Shell(Text('make install')),)),
    Phase('check', (Shell(Text('test -f "$out/lib/libz.so"')),)),
  ),
  impure_host_toolchain=True,
  synopsis='zlib for elfutils and objtool',
)


elfutils = Package(
  name='elfutils',
  version='0.191',
  source=origin(
    name='elfutils-0.191.tar.bz2',
    url='https://sourceware.org/elfutils/ftp/0.191/elfutils-0.191.tar.bz2',
    sha256='0wfqg8a9g27w9savicky6qa8yfa8r9h6qypwcn1p07bd6rqxnxnz',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=_host_tool_inputs(zlib),
  env=Map.of(CC=Text('/usr/bin/gcc')),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(Text(r'''zlib=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^zlib-1.3.1=//p')
if [ -z "$zlib" ]; then exit 1; fi
CPPFLAGS="-I$zlib/include" \
LDFLAGS="-L$zlib/lib -Wl,-rpath,$zlib/lib" \
./configure --prefix="$out" --disable-nls --disable-debuginfod \
  --disable-libdebuginfod --without-zstd --without-bzlib --without-lzma \
  --disable-werror --disable-demangler''')),
      ),
    ),
    Phase(
      'build',
      (
        Shell(
          Text('make MAKEINFO=true -C lib -j16\n' 'make MAKEINFO=true -C libelf -j16')
        ),
      ),
    ),
    Phase('install', (Shell(Text('make MAKEINFO=true -C libelf install')),)),
    Phase(
      'check',
      (Shell(Text('test -f "$out/include/gelf.h" && test -f "$out/lib/libelf.so"')),),
    ),
  ),
  impure_host_toolchain=True,
  synopsis='libelf for kernel objtool',
)


_LINUX_SOURCE = origin(
  name='linux-6.6.30.tar.xz',
  url='https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.6.30.tar.xz',
  sha256='1ilwmgpgvddwkd9nx5999cb6z18scjyq7jklid26k1hg7f35nsmn',
)

_CONFIG_ENABLE = (
  '64BIT',
  'BINFMT_ELF',
  'BINFMT_SCRIPT',
  'BLK_DEV_INITRD',
  'RD_GZIP',
  'DEVTMPFS',
  'DEVTMPFS_MOUNT',
  'TMPFS',
  'PROC_FS',
  'SYSFS',
  'TTY',
  'SERIAL_8250',
  'SERIAL_8250_CONSOLE',
  'PRINTK',
  'MULTIUSER',
  'FUTEX',
  'EPOLL',
  'SIGNALFD',
  'TIMERFD',
  'EVENTFD',
  'UNIX',
  'SHMEM',
  'UNWINDER_FRAME_POINTER',
)
_CONFIG_DISABLE = ('MODULES', 'DEBUG_INFO', 'KEYS', 'SYSTEM_TRUSTED_KEYRING')


def _configure_script() -> Text:
  enable = ' '.join(f'--enable {name}' for name in _CONFIG_ENABLE)
  disable = ' '.join(f'--disable {name}' for name in _CONFIG_DISABLE)
  return Text(
    r'''binutils=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^binutils-2.42=//p')
if [ -z "$binutils" ]; then exit 1; fi
export PATH="$binutils/bin:/usr/bin:/usr/local/bin:$PATH"
gcc12=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0=//p')
sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-sysroot-0=//p')
if [ -z "$gcc12" ] || [ -z "$sysroot" ]; then
  echo "linux needs gcc-12 and bootstrap-sysroot" >&2
  exit 1
fi
cat > gcc-kernel <<EOF
#!/bin/sh
if [ "\$1" = "--version" ]; then
  echo "gcc (GCC) 12.5.0"
  exit 0
fi
exec $gcc12/bin/x86_64-pc-linux-gnu-gcc-12.5.0 -idirafter $sysroot/usr/include -B$sysroot/usr/lib -L$sysroot/usr/lib -Wl,-rpath,$sysroot/usr/lib -Wl,-dynamic-linker,$sysroot/usr/lib/ld-linux-x86-64.so.2 "\$@"
EOF
chmod +x gcc-kernel
cat > host-gcc <<EOF
#!/bin/sh
PATH="/usr/bin:/usr/local/bin:\$PATH" exec /usr/bin/gcc "\$@"
EOF
chmod +x host-gcc
export ARCH=x86_64
make CC="$PWD/gcc-kernel" HOSTCC="$PWD/host-gcc" tinyconfig
scripts/config '''
    + enable
    + ' '
    + disable
    + r'''
make CC="$PWD/gcc-kernel" HOSTCC="$PWD/host-gcc" olddefconfig'''
  )


def _build_script() -> Text:
  return Text(r'''elf=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^elfutils-0.191=//p')
zlib=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^zlib-1.3.1=//p')
if [ -z "$elf" ] || [ -z "$zlib" ]; then exit 1; fi
export LD_LIBRARY_PATH="$elf/lib:$zlib/lib"
make CC="$PWD/gcc-kernel" HOSTCC="$PWD/host-gcc" \
  HOSTCFLAGS="-I$elf/include" \
  HOSTLDFLAGS="-L$elf/lib -L$zlib/lib -Wl,-rpath,$elf/lib -Wl,-rpath,$zlib/lib" \
  -j16 bzImage''')


def _install_script() -> Text:
  return Text(
    'mkdir -p "$out/boot"\n'
    'cp arch/x86/boot/bzImage "$out/boot/vmlinuz"\n'
    'cp System.map "$out/boot/System.map"\n'
    'cp .config "$out/boot/config"'
  )


def _check_script() -> Text:
  return Text(
    'test -s "$out/boot/vmlinuz"\n' 'test "$(wc -c < "$out/boot/vmlinuz")" -gt 500000'
  )


linux_kernel = Package(
  name='linux',
  version='6.6.30',
  source=_LINUX_SOURCE,
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    binutils_2_42,
    bootstrap_binutils,
    gcc_12,
    gnu_make,
    bootstrap_sysroot,
    bison,
    flex,
    bc,
    findutils,
    zlib,
    elfutils,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('configure', (Shell(_configure_script()),)),
    Phase('build', (Shell(_build_script()),)),
    Phase('install', (Shell(_install_script()),)),
    Phase('check', (Shell(_check_script()),)),
  ),
  impure_host_toolchain=True,
  synopsis='Linux 6.6 kernel built with gcc-12',
  description='Source-built bzImage for the SODS bootable image.',
)

__all__ = [
  'bc',
  'binutils_2_42',
  'bison',
  'elfutils',
  'findutils',
  'flex',
  'linux_kernel',
  'zlib',
]
