'''GNU ed, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.packages.lzip import lzip
from sods.pkgs.phases import Phase, Shell

# Guix points the test suite at the input shell instead of /bin/sh.
_patch_test_suite = Shell(Text('sed -i "s|/bin/sh|/bin/bash|" testsuite/check.sh'))

ed = package(
  name='ed',
  version='1.21',
  source=origin(
    name='ed-1.21.tar.lz',
    url='https://mirrors.kernel.org/gnu/ed/ed-1.21.tar.lz',
    urls=('https://ftp.gnu.org/gnu/ed/ed-1.21.tar.lz',),
    sha256='0xddpcdsdhf1cx7izk9l5dmf8vakjx5ncm1cy1f3libxfac4kqk0',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  native_inputs=(lzip,),
  phases=gnu_build_system.phases.after(
    'unpack', Phase('patch-test-suite', (_patch_test_suite,))
  ),
  configure_flags=(Text('CC=gcc'),),
  synopsis='Line-oriented text editor',
  description='GNU ed is a line-oriented text editor.',
  home_page='https://www.gnu.org/software/ed/',
  license='GPL-3.0-or-later',
)
