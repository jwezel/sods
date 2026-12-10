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


bootstrap_binaries = Package(
  name='bootstrap-binaries',
  version=_source('bootstrap-binaries').version,
  source=_source('bootstrap-binaries').origin(),
  build_system=trivial_build_system,
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('install', (Shell(_INSTALL_SCRIPT),)),
  ),
  impure_host_toolchain=True,
  synopsis='Static bootstrap userland from Guix',
  description=(
    'Static bash, coreutils, sed, grep, awk, tar, and xz used to unpack the '
    'rest of the Guix bootstrap seed.'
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
  inputs=(bootstrap_binaries,),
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


bootstrap_guile = Package(
  name='bootstrap-guile',
  version=_source('bootstrap-guile').version,
  source=_source('bootstrap-guile').origin(),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(bootstrap_binaries,),
  phases=_phases(
    Phase('install', (Shell(_INSTALL_SCRIPT),)),
    Phase(
      'wrap',
      (
        Shell(Text(r'''bash_path=$(command -v bash)
mv "$out/bin/guile" "$out/bin/.guile-real"
{
  printf '#!%s\n' "$bash_path"
  printf 'export GUILE_SYSTEM_PATH=%s/share/guile/2.0\n' "$out"
  printf 'export GUILE_SYSTEM_COMPILED_PATH=%s/lib/guile/2.0/ccache\n' "$out"
  printf 'exec %s "$@"\n' "$out/bin/.guile-real"
} > "$out/bin/guile"
chmod +x "$out/bin/guile"''')),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/guile" --version > /dev/null')),)),
  ),
  synopsis='Bootstrap Guile from Guix',
  description='Prebuilt Guile 2.0 with its load paths set by a wrapper.',
)


BOOTSTRAP_PACKAGES = (
  bootstrap_binaries,
  bootstrap_guile,
  bootstrap_linux_headers,
  bootstrap_binutils,
  bootstrap_glibc,
  bootstrap_gcc,
)

__all__ = [
  'BOOTSTRAP_PACKAGES',
  'bootstrap_binaries',
  'bootstrap_binutils',
  'bootstrap_gcc',
  'bootstrap_glibc',
  'bootstrap_guile',
  'bootstrap_linux_headers',
]
