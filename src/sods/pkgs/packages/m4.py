'''GNU M4, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

# Guix skips test 5: it raises SIGINT in a child and the container has no
# signal handler, so the parent sees the return code instead of a signal.
_disable_test = Shell(Text('sed -i "s/4 5 6/4 6/" tests/test-execute.sh'))

m4 = package(
  name='m4',
  version='1.4.19',
  source=origin(
    name='m4-1.4.19.tar.xz',
    url='https://mirrors.kernel.org/gnu/m4/m4-1.4.19.tar.xz',
    urls=('https://ftp.gnu.org/gnu/m4/m4-1.4.19.tar.xz',),
    sha256='15mghcksh11saylpm86h1zkz4in0rbi0pk8i6nqxkdikdmfdxbk3',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.after(
    'unpack', Phase('disable-test', (_disable_test,))
  ),
  # GCC 16 defaults to C23, where gnulib's [[nodiscard]] placement in
  # gl_oset.h is rejected; GNU17 selects the __attribute__ branch.
  configure_flags=(Text('CFLAGS=-O2 -g -std=gnu17'),),
  synopsis='Macro processor',
  description='GNU M4 is a macro processor used by the GNU build system.',
  home_page='https://www.gnu.org/software/m4/',
  license='GPL-3.0-or-later',
)
