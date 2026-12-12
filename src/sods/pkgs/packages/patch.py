'''GNU patch, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.packages.ed import ed

patch = package(
  name='patch',
  version='2.8',
  source=origin(
    name='patch-2.8.tar.xz',
    url='https://mirrors.kernel.org/gnu/patch/patch-2.8.tar.xz',
    urls=('https://ftp.gnu.org/gnu/patch/patch-2.8.tar.xz',),
    sha256='1qssgwgy3mfahkpgg99a35gl38vamlqb15m3c2zzrd62xrlywz7q',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  native_inputs=(ed,),
  synopsis='Apply differences to originals',
  description='GNU patch applies diffs to files, with optional backups.',
  home_page='https://www.gnu.org/software/patch/',
  license='GPL-3.0-or-later',
)
