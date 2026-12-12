'''GNU Flex, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

flex = package(
  name='flex',
  version='2.6.4',
  source=origin(
    name='flex-2.6.4.tar.gz',
    url='https://github.com/westes/flex/releases/download/v2.6.4/flex-2.6.4.tar.gz',
    sha256='15g9bv236nzi665p9ggqjlfn4dwck5835vf0bbw2cz7h5c1swyp8',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='Fast lexical analyser generator',
  description='Flex generates C scanners from regular-expression rules.',
  home_page='https://github.com/westes/flex',
  license='BSD-2-Clause',
)
