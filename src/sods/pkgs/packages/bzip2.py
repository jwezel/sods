'''bzip2, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

_build_shared_lib = Shell(Text('make -f Makefile-libbz2_so'))

_install_shared_lib = Shell(Text('''libdir="$out/lib"
mkdir -p "$libdir"
lib=$(basename "$(ls libbz2.so.* | head -1)")
cp -f "$lib" "$libdir/"
version=${lib#libbz2.so.}
base=libbz2.so
remaining=$version
while [ -n "$remaining" ]; do
  first=${remaining%%.*}
  case "$remaining" in
    *.*) remaining=${remaining#*.} ;;
    *) remaining= ;;
  esac
  sofile="$base.$first"
  ln -sf "$sofile" "$libdir/$base"
  base=$sofile
done'''))

_move_static_lib = Shell(
  Text('mkdir -p "$static/lib"\nmv "$out/lib/libbz2.a" "$static/lib/"')
)

_patch_scripts = Shell(Text('sed -i "s|/bin/rm|rm|" "$out/bin/bzdiff"'))

bzip2 = package(
  name='bzip2',
  version='1.0.8',
  source=origin(
    name='bzip2-1.0.8.tar.gz',
    url='https://sourceware.org/pub/bzip2/bzip2-1.0.8.tar.gz',
    sha256='0s92986cv0p692icqlw1j42y9nld8zd83qwhzbqd61p1dqbh6nmb',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.replace('configure', (Shell(Text('true')),))
  .replace('install', (Shell(Text('make install PREFIX="$out"')),))
  .before('build', Phase('build-shared-lib', (_build_shared_lib,)))
  .after('install', Phase('install-shared-lib', (_install_shared_lib,)))
  .after('install-shared-lib', Phase('move-static-lib', (_move_static_lib,)))
  .after('move-static-lib', Phase('patch-scripts', (_patch_scripts,))),
  outputs=('out', 'static'),
  synopsis='High-quality data compression program',
  description='bzip2 is a patent-free, high-quality data compressor.',
  home_page='https://sourceware.org/bzip2/',
  license='BSD-4-Clause',
)
