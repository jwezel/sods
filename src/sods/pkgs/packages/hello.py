'''GNU hello, built purely from the bootstrap toolchain.

This is the first package that refuses the host toolchain bridge: its builder
is the static bootstrap bash, its compiler and make come from the seed chain,
and ``ldd`` resolves the bootstrap glibc inside the store.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.commencement import gnu_make
from sods.pkgs.kernel import binutils_2_42
from sods.pkgs.modern import (
  cc_glibc,
  findutils_stage1,
  glibc,
  linux_headers,
  modern_sysroot,
)
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Shell

# The static seed has no `diff`, so the upstream check scripts cannot run.
# This direct check still proves that the binary starts, uses the store glibc,
# and prints the expected greeting.
_check_hello = Shell(
  Text(
    'test "$("$out/bin/hello")" = "Hello, world!" && '
    '"$out/bin/hello" --version | grep -q "hello (GNU hello) 2.12.3"'
  )
)

hello = package(
  name='hello',
  version='2.12.3',
  source=origin(
    name='hello-2.12.3.tar.gz',
    url='https://mirrors.kernel.org/gnu/hello/hello-2.12.3.tar.gz',
    urls=('https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz',),
    sha256='183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd',
  ),
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    binutils_2_42,
    linux_headers,
    glibc,
    gnu_make,
    cc_glibc,
    modern_sysroot,
    findutils_stage1,
  ),
  build_system=gnu_build_system,
  env=Map.of(CPPFLAGS=Text('-DGNULIB_defined_F_DUPFD_CLOEXEC=0')),
  phases=gnu_build_system.phases.replace('check', (_check_hello,)),
  synopsis='Example GNU package',
  description='GNU Hello prints a greeting and exits.',
  home_page='https://www.gnu.org/software/hello/',
  license='GPL-3.0-or-later',
)
