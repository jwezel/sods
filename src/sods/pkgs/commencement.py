'''The first source-built tools in the bootstrap chain.

`gnu_make` is built with the Guix bootstrap GCC and binutils.  It is the make
that the later source packages (gcc-4.9 and on) will use.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.bootstrap import (
  bootstrap_binaries,
  bootstrap_binutils,
  bootstrap_gcc,
  bootstrap_glibc,
  bootstrap_linux_headers,
)
from sods.pkgs.buildsystems import UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell


def _phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            './configure --prefix="$out" --without-guile --disable-nls '
            '--disable-dependency-tracking'
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('./build.sh')),)),
    Phase('install', (Shell(Text('./make install')),)),
    Phase(
      'check',
      (Shell(Text('"$out/bin/make" --version | grep -q "GNU Make 4.4.1"')),),
    ),
  )


gnu_make = Package(
  name='gnu-make',
  version='4.4.1',
  source=origin(
    name='make-4.4.1.tar.gz',
    url='https://ftp.gnu.org/gnu/make/make-4.4.1.tar.gz',
    sha256='1cwgcmwdn7gqn5da2ia91gkyiqs9birr10sy5ykpkaxzcwfzn5nx',
  ),
  build_system=trivial_build_system,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    bootstrap_binutils,
    bootstrap_gcc,
    bootstrap_glibc,
    bootstrap_linux_headers,
  ),
  phases=_phases(),
  synopsis='GNU Make built with the bootstrap toolchain',
  description='First source-built tool of the gcc-4.9 → Python chain.',
)

__all__ = ['gnu_make']
