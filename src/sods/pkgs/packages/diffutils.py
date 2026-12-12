'''GNU Diffutils, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

diffutils = package(
  name='diffutils',
  version='3.12',
  source=origin(
    name='diffutils-3.12.tar.xz',
    url='https://mirrors.kernel.org/gnu/diffutils/diffutils-3.12.tar.xz',
    urls=('https://ftp.gnu.org/gnu/diffutils/diffutils-3.12.tar.xz',),
    sha256='1zbxf8vv7z18ypddwqgzj51n426k959fiv4wxbyl34b0r2gpz2vw',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='Comparing and merging files',
  description='GNU Diffutils compares files and reports their differences.',
  home_page='https://www.gnu.org/software/diffutils/',
  license='GPL-3.0-or-later',
)
