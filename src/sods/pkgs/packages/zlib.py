'''zlib, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

_move_static_library = Shell(
  Text('mkdir -p "$static/lib"\nmv "$out/lib/libz.a" "$static/lib/"')
)

_zlib_phases = (
  gnu_build_system.phases.replace(
    'configure', (Shell(Text('./configure --prefix="$out"')),)
  )
  .skip('check')
  .after('install', Phase('move-static-library', (_move_static_library,)))
)

zlib = package(
  name='zlib',
  version='1.3.1',
  source=origin(
    name='zlib-1.3.1.tar.gz',
    url='https://zlib.net/fossils/zlib-1.3.1.tar.gz',
    sha256='08yzf8xz0q7vxs8mnn74xmpxsrs6wy0aan55lpmpriysvyvv54ws',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=_zlib_phases,
  outputs=('out', 'static'),
  synopsis='Compression library',
  description='A massively spiffy yet delicately unobtrusive compression library.',
  home_page='https://zlib.net/',
  license='Zlib',
)
