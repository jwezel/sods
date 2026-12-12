'''GNU sed, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

sed = package(
  name='sed',
  version='4.9',
  source=origin(
    name='sed-4.9.tar.gz',
    url='https://mirrors.kernel.org/gnu/sed/sed-4.9.tar.gz',
    urls=('https://ftp.gnu.org/gnu/sed/sed-4.9.tar.gz',),
    sha256='0bi808vfkg3szmpy9g5wc7jnn2yk6djiz412d30km9rky0c8liyi',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='Stream editor',
  description='GNU sed is a non-interactive, text stream editor.',
  home_page='https://www.gnu.org/software/sed/',
  license='GPL-3.0-or-later',
)
