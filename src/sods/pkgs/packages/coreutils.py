'''GNU Coreutils, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

# Match Guix's x86_64 test adjustments: this test fails on btrfs, and inotify
# may be unavailable in the sandbox.
_adjust_tests = Shell(
  Text(
    "sed -i '1a exit 77' tests/cp/reflink-auto.sh\n"
    "sed -i '/inotify-dir-recreate/d' Makefile.in\n"
    "sed -i 's/ test-stdalign\\$(EXEEXT) / /g' gnulib-tests/Makefile.in\n"
    "sed -i 's/ test-chown\\$(EXEEXT) / /g' gnulib-tests/Makefile.in\n"
    "sed -i 's/ test-fchownat\\$(EXEEXT) / /g' gnulib-tests/Makefile.in\n"
    "sed -i 's/ test-lchown\\$(EXEEXT) / /g' gnulib-tests/Makefile.in\n"
    'for test in tests/chgrp/basic.sh tests/chgrp/default-no-deref.sh \\\n'
    '            tests/chgrp/no-x.sh tests/chgrp/posix-H.sh \\\n'
    '            tests/chgrp/recurse.sh; do\n'
    '  sed -i \'1a exit 77\' "$test"\n'
    'done'
  )
)

coreutils = package(
  name='coreutils',
  version='9.1',
  source=origin(
    name='coreutils-9.1.tar.xz',
    url='https://mirrors.kernel.org/gnu/coreutils/coreutils-9.1.tar.xz',
    urls=('https://ftp.gnu.org/gnu/coreutils/coreutils-9.1.tar.xz',),
    sha256='08q4b0w7mwfxbqjs712l6wrwl2ijs7k50kssgbryg9wbsw8g98b1',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.after(
    'unpack', Phase('adjust-tests', (_adjust_tests,))
  ),
  synopsis='Core GNU utilities',
  description='GNU Coreutils provides the basic POSIX file, text, and shell tools.',
  home_page='https://www.gnu.org/software/coreutils/',
  license='GPL-3.0-or-later',
)
