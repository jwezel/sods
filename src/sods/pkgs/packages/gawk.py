'''GNU gawk, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

# Guix removes the dependency on util-linux's 'more'; keep the same adjustment
# so the test infrastructure works without the host's extra PATH entry.
_adjust_test_infrastructure = Shell(Text("sed -i 's/| more//g' test/Makefile"))

gawk = package(
  name='gawk',
  version='5.3.0',
  source=origin(
    name='gawk-5.3.0.tar.xz',
    url='https://mirrors.kernel.org/gnu/gawk/gawk-5.3.0.tar.xz',
    urls=('https://ftp.gnu.org/gnu/gawk/gawk-5.3.0.tar.xz',),
    sha256='02x97iyl9v84as4rkdrrkfk2j4vy4r3hpp3rkp3gh3qxs79id76a',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.before(
    'check',
    Phase('adjust-test-infrastructure', (_adjust_test_infrastructure,)),
  ),
  # GCC 14 turns the intentional function-pointer cast in io.c into an
  # error; Guix's toolchain accepts it, so downgrade it here.
  configure_flags=(Text('CFLAGS=-O2 -g -Wno-error=incompatible-pointer-types'),),
  synopsis='Text scanning and processing language',
  description='Gawk is the GNU implementation of the AWK programming language.',
  home_page='https://www.gnu.org/software/gawk/',
  license='GPL-3.0-or-later',
)
