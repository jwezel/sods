'''Packages built from the pinned Guix bootstrap tarballs.

These replace the former hex0…hex52 ladder.  ``bootstrap-binaries`` is the
only impure extraction step: it unpacks Guix's static binaries with the host
``tar``.  Every later package is a pure build whose ``bash`` comes from that
output, and whose ``tar``/``xz``/``sed`` come from the same ``bin`` directory.
'''

from __future__ import annotations

from sods.bootstrap.guix import BootstrapSource, bootstrap_source
from sods.core.text import Text
from sods.pkgs.buildsystems import UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell

_INSTALL_SCRIPT = Text('mkdir -p "$out"\n' 'cp -a . "$out/"\n' 'chmod -R u+w "$out"')


def _source(name: str) -> BootstrapSource:
  return bootstrap_source(name)


def _phases(*steps: Phase) -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    *steps,
  )


bootstrap_bash = Package(
  name='bootstrap-bash',
  version=_source('bootstrap-bash').version,
  fixed_origin=_source('bootstrap-bash').origin(),
  description='Static bootstrap bash executable.',
)

bootstrap_mkdir = Package(
  name='bootstrap-mkdir',
  version=_source('bootstrap-mkdir').version,
  fixed_origin=_source('bootstrap-mkdir').origin(),
  description='Static bootstrap mkdir executable.',
)

bootstrap_tar = Package(
  name='bootstrap-tar',
  version=_source('bootstrap-tar').version,
  fixed_origin=_source('bootstrap-tar').origin(),
  description='Static bootstrap tar executable.',
)

bootstrap_xz = Package(
  name='bootstrap-xz',
  version=_source('bootstrap-xz').version,
  fixed_origin=_source('bootstrap-xz').origin(),
  description='Static bootstrap xz executable.',
)


bootstrap_binaries = Package(
  name='bootstrap-binaries',
  version=_source('bootstrap-binaries').version,
  source=_source('bootstrap-binaries').origin(),
  build_system=trivial_build_system,
  builder=bootstrap_bash,
  inputs=(bootstrap_bash, bootstrap_mkdir, bootstrap_tar, bootstrap_xz),
  needs_source_dir=False,
  phases=Phases.of(
    Phase(
      'unpack',
      (
        Shell(Text(r'''tar=
xz=
while IFS='=' read -r key value; do
  case $key in
    bootstrap-tar-20131110) tar=$value ;;
    bootstrap-xz-20131110) xz=$value ;;
  esac
done <<EOF
$SODS_INPUTS
EOF
if [ -z "$tar" ] || [ -z "$xz" ]; then
  echo "bootstrap-binaries needs the seeded tar and xz" >&2
  exit 1
fi
"$xz" -dc "$src" | "$tar" -xf - -C "$out" --strip-components=1''')),
      ),
    ),
    Phase(
      'check',
      (
        Shell(
          Text(
            'test -x "$out/bin/bash" && test -x "$out/bin/tar" && '
            'test -x "$out/bin/xz"'
          )
        ),
      ),
    ),
  ),
  synopsis='Static bootstrap userland from Guix',
  description=(
    'Static bash, coreutils, sed, grep, awk, tar, and xz extracted with the '
    'seeded tar and xz.'
  ),
)


bootstrap_linux_headers = Package(
  name='bootstrap-linux-headers',
  version=_source('bootstrap-linux-headers').version,
  source=_source('bootstrap-linux-headers').origin(),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(bootstrap_binaries,),
  phases=_phases(
    Phase('install', (Shell(_INSTALL_SCRIPT),)),
    Phase('check', (Shell(Text('test -d "$out/include"')),)),
  ),
  synopsis='Bootstrap Linux-libre headers from Guix',
  description='Linux-libre headers for the bootstrap toolchain.',
)


bootstrap_binutils = Package(
  name='bootstrap-binutils',
  version=_source('bootstrap-binutils').version,
  source=_source('bootstrap-binutils').origin(),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(bootstrap_binaries,),
  phases=_phases(
    Phase('install', (Shell(_INSTALL_SCRIPT),)),
    Phase('check', (Shell(Text('"$out/bin/ld" --version > /dev/null')),)),
  ),
  synopsis='Bootstrap GNU Binutils from Guix',
  description='Prebuilt GNU Binutils used by the bootstrap GCC.',
)


bootstrap_glibc = Package(
  name='bootstrap-glibc',
  version=_source('bootstrap-glibc').version,
  source=_source('bootstrap-glibc').origin(),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(bootstrap_binaries, bootstrap_binutils),
  phases=_phases(
    Phase('install', (Shell(_INSTALL_SCRIPT),)),
    Phase(
      'patch-linker-scripts',
      (
        Shell(Text(r'''for script in "$out/lib/libc.so" "$out/lib/libpthread.so"; do
  if [ -f "$script" ]; then
    sed -i -E "s#/[^ ]+/lib/(libc|libh|libm|libpthread|ld)#$out/lib/\1#g" "$script"
  fi
done''')),
      ),
    ),
    Phase(
      'libpthread-nonshared',
      (
        Shell(
          Text(
            'if [ ! -e "$out/lib/libpthread_nonshared.a" ]; then\n'
            '  ar rc "$out/lib/libpthread_nonshared.a"\n'
            'fi'
          )
        ),
      ),
    ),
    Phase(
      'check',
      (Shell(Text('test -e "$out/lib/ld-linux-x86-64.so.2"')),),
    ),
  ),
  synopsis='Bootstrap GNU C Library from Guix',
  description=(
    'Prebuilt GNU C Library and headers.  The bundled linker scripts point '
    'at Guix store placeholders and are rewritten to this output.'
  ),
)


bootstrap_gcc = Package(
  name='bootstrap-gcc',
  version=_source('bootstrap-gcc').version,
  source=_source('bootstrap-gcc').origin(),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    bootstrap_glibc,
    bootstrap_linux_headers,
  ),
  phases=_phases(
    Phase('install', (Shell(_INSTALL_SCRIPT),)),
    Phase(
      'wrap',
      (
        Shell(
          Text(
            r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-glibc=//p')
if [ -z "$glibc" ]; then
  echo "bootstrap-gcc needs bootstrap-glibc" >&2
  exit 1
fi
bash_path=$(command -v bash)
for program in gcc g++; do
  if [ -e "$out/bin/$program" ]; then
    mv "$out/bin/$program" "$out/bin/.$program-wrapped"
    {
      printf '#!%s\n' "$bash_path"
      printf 'exec %s' "$out/bin/.$program-wrapped"
      printf ' -I%s/include -B%s/lib' "$glibc" "$glibc"
      printf ' -Wl,-rpath -Wl,%s/lib' "$glibc"
      printf ' -Wl,-dynamic-linker -Wl,%s/lib/ld-linux-x86-64.so.2' "$glibc"
      printf ' "$@"\n'
    } > "$out/bin/$program"
    chmod +x "$out/bin/$program"
  fi
done'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/gcc" --version > /dev/null')),)),
  ),
  synopsis='Bootstrap GNU Compiler Collection from Guix',
  description=(
    'Prebuilt GCC 4.8.2 wrapped with the bootstrap glibc include path, '
    'library path, rpath, and dynamic linker.'
  ),
)


BOOTSTRAP_PACKAGES = (
  bootstrap_binaries,
  bootstrap_linux_headers,
  bootstrap_binutils,
  bootstrap_glibc,
  bootstrap_gcc,
)

__all__ = [
  'BOOTSTRAP_PACKAGES',
  'bootstrap_bash',
  'bootstrap_mkdir',
  'bootstrap_tar',
  'bootstrap_xz',
  'bootstrap_binaries',
  'bootstrap_binutils',
  'bootstrap_gcc',
  'bootstrap_glibc',
  'bootstrap_linux_headers',
]
