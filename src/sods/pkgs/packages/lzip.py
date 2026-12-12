'''GNU lzip, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

lzip = package(
  name='lzip',
  version='1.25',
  source=origin(
    name='lzip-1.25.tar.gz',
    url='https://download.savannah.gnu.org/releases/lzip/lzip-1.25.tar.gz',
    sha256='0vx5y39y6ipks1lcc203mrxx7x9xf04nx1dxyl9m2gxqixnqlh89',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='Lossless data compressor based on the LZMA algorithm',
  description='Lzip is a lossless compressor with a gzip-like interface.',
  home_page='https://www.nongnu.org/lzip/lzip.html',
  license='GPL-3.0-or-later',
)
