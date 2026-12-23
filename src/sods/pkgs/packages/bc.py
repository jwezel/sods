'''GNU bc 1.07.1, the kernel-tool version.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.packages.ed import ed
from sods.pkgs.phases import Phase, Shell

# Build only the calculator programs and skip the texinfo manual, which needs
# makeinfo from texinfo.
_BUILD = Shell(Text('make -C lib\nmake -C bc\nmake -C dc'))
_INSTALL = Shell(Text('make -C bc install\nmake -C dc install'))

bc = package(
  name='bc',
  version='1.07.1',
  source=origin(
    name='bc-1.07.1.tar.gz',
    url='https://mirrors.kernel.org/gnu/bc/bc-1.07.1.tar.gz',
    urls=('https://ftp.gnu.org/gnu/bc/bc-1.07.1.tar.gz',),
    sha256='0amh9ik44jfg66csyvf4zz1l878c4755kjndq9j0270akflgrbb2',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  # bc's generated libmath.h is post-processed by an `ed` script.
  native_inputs=(ed,),
  configure_flags=(Text('--without-readline'),),
  phases=gnu_build_system.phases.skip('check')
  .replace('build', (_BUILD,))
  .replace('install', (_INSTALL,)),
  synopsis='Arbitrary precision numeric processing language',
  description='bc is an arbitrary precision calculator with the dc utility.',
  home_page='https://www.gnu.org/software/bc/',
  license='GPL-3.0-or-later',
)
