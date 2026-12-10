'''A source-built Linux kernel for the bootable image.

The kernel itself is compiled by the source-built gcc-12.  Its Kconfig and
host build tools (bison, flex, bc, find, libelf) still come from the host
toolchain; replacing those is follow-up work.
'''

from __future__ import annotations

from sods.core.text import Text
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
    url='https://ftp.gnu.org/gnu/binutils/binutils-2.42.tar.xz',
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
  return Text(
    r'''binutils=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^binutils-2.42=//p')
if [ -z "$binutils" ]; then exit 1; fi
export PATH="$binutils/bin:/usr/bin:/usr/local/bin:$PATH"
make CC="$PWD/gcc-kernel" HOSTCC="$PWD/host-gcc" -j16 bzImage'''
  )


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

__all__ = ['binutils_2_42', 'linux_kernel']
