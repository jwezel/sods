'''GNU Make, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

# Guix applies make-impure-dirs.patch to hide /usr/include and /usr/lib.
# This is a host-toolchain build, so /usr is visible anyway, and the patch
# makes make's own .INCLUDE_DIRS test fail.  Keep the host search paths.
make = package(
  name='make',
  version='4.4.1',
  source=origin(
    name='make-4.4.1.tar.gz',
    url='https://mirrors.kernel.org/gnu/make/make-4.4.1.tar.gz',
    urls=('https://ftp.gnu.org/gnu/make/make-4.4.1.tar.gz',),
    sha256='1cwgcmwdn7gqn5da2ia91gkyiqs9birr10sy5ykpkaxzcwfzn5nx',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  # The host has Guile, but the seed deliberately avoids it.  Make's Guile
  # extension is optional, so build without it.
  configure_flags=(Text('--without-guile'),),
  synopsis='Remake files automatically',
  description='GNU Make controls the generation of files from their sources.',
  home_page='https://www.gnu.org/software/make/',
  license='GPL-3.0-or-later',
)
