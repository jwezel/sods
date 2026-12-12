'''GNU which, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

which = package(
  name='which',
  version='2.21',
  source=origin(
    name='which-2.21.tar.gz',
    url='https://mirrors.kernel.org/gnu/which/which-2.21.tar.gz',
    urls=('https://ftp.gnu.org/gnu/which/which-2.21.tar.gz',),
    sha256='1bgafvy3ypbhhfznwjv1lxmd6mci3x1byilnnkc7gcr486wlb8pl',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='Find full path of shell commands',
  description='The which program finds the location of executables in PATH.',
  home_page='https://gnu.org/software/which/',
  license='GPL-3.0-or-later',
)
