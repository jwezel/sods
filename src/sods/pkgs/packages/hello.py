'''GNU hello, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

hello = package(
  name='hello',
  version='2.12.3',
  source=origin(
    name='hello-2.12.3.tar.gz',
    url='https://mirrors.kernel.org/gnu/hello/hello-2.12.3.tar.gz',
    urls=('https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz',),
    sha256='183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='Example GNU package',
  description='GNU Hello prints a greeting and exits.',
  home_page='https://www.gnu.org/software/hello/',
  license='GPL-3.0-or-later',
)
