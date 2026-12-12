'''GNU gzip, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

# Guix points gunzip at the absolute gzip binary so it works outside a profile.
_absolute_gzip = Shell(Text('sed -i "s|exec \'gzip\'|exec $out/bin/gzip|" gunzip.in'))

gzip = package(
  name='gzip',
  version='1.14',
  source=origin(
    name='gzip-1.14.tar.xz',
    url='https://mirrors.kernel.org/gnu/gzip/gzip-1.14.tar.xz',
    urls=('https://ftp.gnu.org/gnu/gzip/gzip-1.14.tar.xz',),
    sha256='1ihaii7d3vznvj9vk1fkmpvd7pqbz0c8fyzr2pvgs2r2pn0vi9q1',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.skip('check').after(
    'unpack', Phase('use-absolute-name-of-gzip', (_absolute_gzip,))
  ),
  configure_flags=(Text('ac_cv_prog_LESS="less"'),),
  synopsis='General file (de)compression',
  description='GNU Gzip provides data compression and decompression utilities.',
  home_page='https://www.gnu.org/software/gzip/',
  license='GPL-3.0-or-later',
)
