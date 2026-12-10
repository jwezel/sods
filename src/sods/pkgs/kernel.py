'''A source-built Linux kernel for the bootable image.

The kernel itself is compiled by the source-built gcc-12.  Its Kconfig and
host build tools (bison, flex, bc, find, libelf) still come from the host
toolchain; replacing those is follow-up work.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.bootstrap import bootstrap_binaries, bootstrap_binutils
from sods.pkgs.buildsystems import UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.commencement import gcc_12, gnu_make, bootstrap_sysroot
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell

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
    r'''export PATH="/usr/bin:/usr/local/bin:$PATH"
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
export ARCH=x86_64
make tinyconfig
scripts/config '''
    + enable
    + ' '
    + disable
    + r'''
make olddefconfig'''
  )


def _build_script() -> Text:
  return Text(r'''export PATH="/usr/bin:/usr/local/bin:$PATH"
make CC="$PWD/gcc-kernel" HOSTCC=/usr/bin/gcc -j16 bzImage''')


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

__all__ = ['linux_kernel']
