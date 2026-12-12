'''file, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

file = package(
  name='file',
  version='5.46',
  source=origin(
    name='file-5.46.tar.gz',
    url='https://astron.com/pub/file/file-5.46.tar.gz',
    urls=('http://ftp.astron.com/pub/file/file-5.46.tar.gz',),
    sha256='1230v1sks2p4ijc7x68iy2z9sqfm17v5lmfwbq9l7ib0qp3pgk69',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  synopsis='File type guesser',
  description='The file command guesses file types from their contents.',
  home_page='https://www.darwinsys.com/file/',
  license='BSD-2-Clause',
)
