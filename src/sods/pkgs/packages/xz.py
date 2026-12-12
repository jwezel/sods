'''XZ Utils, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

_move_static_lib = Shell(
  Text(
    'mkdir -p "$static/lib"\n'
    'mv "$out/lib/liblzma.a" "$static/lib/"\n'
    "sed -i \"s/^old_library='liblzma.a'/old_library=''/\" "
    '"$out/lib/liblzma.la"'
  )
)

xz = package(
  name='xz',
  version='5.4.5',
  source=origin(
    name='xz-5.4.5.tar.gz',
    url='https://tukaani.org/xz/xz-5.4.5.tar.gz',
    sha256='1mmpwl4kg1vs6n653gkaldyn43dpbjh8gpk7sk0gps5f6jwr0p0k',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.after(
    'install', Phase('move-static-lib', (_move_static_lib,))
  ),
  outputs=('out', 'static'),
  synopsis='General-purpose data compression',
  description='XZ Utils provide high-ratio lossless data compression.',
  home_page='https://tukaani.org/xz/',
  license='Public Domain',
)
