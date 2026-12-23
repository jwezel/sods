'''GNU Bison, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

bison = package(
  name='bison',
  version='3.8.2',
  source=origin(
    name='bison-3.8.2.tar.xz',
    url='https://mirrors.kernel.org/gnu/bison/bison-3.8.2.tar.xz',
    urls=('https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz',),
    sha256='1wjvbbzrr16k1jlby3l436an3kvv492h08arbnf0gwgprha05flv',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  # Bison's autotest suite takes many minutes and is not needed to provide the
  # parser generator for imported packages.
  phases=gnu_build_system.phases.skip('check'),
  # Bison 3.8.2's gnulib assumes the older glibc interfaces; these are the
  # same compatibility defines used by the kernel bison build.
  env=Map.of(
    CPPFLAGS=Text(
      '-D_GNU_SOURCE -DO_BINARY=0 -DO_TEXT=0 '
      '-DGNULIB_defined_F_DUPFD_CLOEXEC=0 '
      '-Dposix_spawn_file_actions_addchdir='
      'posix_spawn_file_actions_addchdir_np'
    ),
  ),
  synopsis='Yacc-compatible parser generator',
  description='GNU Bison builds deterministic or generalized LR parsers.',
  home_page='https://www.gnu.org/software/bison/',
  license='GPL-3.0-or-later',
)
