'''GNU Readline 8.2, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.packages.ncurses import ncurses
from sods.pkgs.phases import Phase, Shell

_link_patch = r'''This patch is to make sure that `libncurses' is among the `NEEDED'
dependencies of `libreadline.so' and `libhistory.so'.

Failing to do that, applications linking against Readline are
forced to explicitly link against libncurses as well; in addition,
this trick doesn't work when using GNU ld's `--as-needed'.

--- shlib/Makefile.in	2009-01-06 18:03:22.000000000 +0100
+++ shlib/Makefile.in	2009-07-27 14:43:25.000000000 +0200
@@ -84,7 +84,7 @@ SHOBJ_LDFLAGS = @SHOBJ_LDFLAGS@
 SHOBJ_XLDFLAGS = @SHOBJ_XLDFLAGS@
 SHOBJ_LIBS = @SHOBJ_LIBS@
 
-SHLIB_XLDFLAGS = @LDFLAGS@ @SHLIB_XLDFLAGS@
+SHLIB_XLDFLAGS = @LDFLAGS@ @SHLIB_XLDFLAGS@ -lncurses
 SHLIB_LIBS = @SHLIB_LIBS@
 
 SHLIB_DOT = @SHLIB_DOT@
'''

_apply_patches = Shell(
  Text(
    "printf '%s\\n' \"$SODS_SOURCES\" | while IFS='=' read -r name path; do\n"
    '  patch -p0 --batch < "$path"\n'
    'done\n'
    'cat > "$TMPDIR/readline-link-ncurses.patch" <<\'RL_PATCH\'\n'
    + _link_patch
    + 'RL_PATCH\n'
    'patch -p0 --batch < "$TMPDIR/readline-link-ncurses.patch"'
  )
)

_patch_series = (
  origin(
    name='readline82-001',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-001',
    sha256='1xxgfgr6hn3ads8m8xsrdi1kbx1f3s69k0danpd9x4haqhg7zydv',
  ),
  origin(
    name='readline82-002',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-002',
    sha256='0ly0siy6qy3l7hv12847adpfa34yq1w4qz9qkw6vrxv25j106rg0',
  ),
  origin(
    name='readline82-003',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-003',
    sha256='1c5cwvvkx9mfmpaapymq9cavmzh4fnagkjlchsqx4vml8sx8gx94',
  ),
  origin(
    name='readline82-004',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-004',
    sha256='1b15sndx9v5vj3x1f3h73099nlagknx4rbfpd5ldrbw2xgm2wmvr',
  ),
  origin(
    name='readline82-005',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-005',
    sha256='16ac25jz1a1mgkpfp1sydqf6qpsfh0s0dcmrnjpqbhg5va3s6av2',
  ),
  origin(
    name='readline82-006',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-006',
    sha256='18gmh6y3klh0vv28cyqz4is3rlb32pl7f1kf5r482kfjq3w5zd67',
  ),
  origin(
    name='readline82-007',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-007',
    sha256='1xmnpahs983n4w0gn3j0wr8nh1dpva33yj7fvfmhm46ph2wsa4ar',
  ),
  origin(
    name='readline82-008',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-008',
    sha256='0smjjzhwxi2ibpdisnk53lh1pzgka6rhlqyh3662xy69v34ysxx1',
  ),
  origin(
    name='readline82-009',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-009',
    sha256='05m1fwbs7mbs3pz3pg87gbbayandrrcgaqawzliqb6g1jbk8b61x',
  ),
  origin(
    name='readline82-010',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-010',
    sha256='0k3vyrjs2g6y2cfs03l2gp37fhxgqpiwvxb1c7z4q88cbb32x3km',
  ),
  origin(
    name='readline82-011',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-011',
    sha256='1msdahvz56l9m5m69a87zp2c7qrfv0dxwd09rj1697isgy83s0g0',
  ),
  origin(
    name='readline82-012',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-012',
    sha256='1lybzig73pqpcbw79im0kn6299lkcbnh24yigygn5jm2sj7dz2kc',
  ),
  origin(
    name='readline82-013',
    method='local',
    path='src/sods/pkgs/patches/readline-8.2/readline82-013',
    sha256='1a48lyrhvn6nbj5qhradfpbbs3md5maz7wb32yvaghvfgnak990y',
  ),
)

_configure_readline = Shell(
  Text(
    r'''ncurses=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^ncurses-6.2.20210619=//p')
if [ -z "$ncurses" ]; then
  echo "readline needs the ncurses input" >&2
  exit 1
fi
./configure --prefix="$out"   CPPFLAGS="-I$ncurses/include"   LDFLAGS="-L$ncurses/lib -Wl,-rpath,$ncurses/lib"'''
  )
)

readline = package(
  name='readline',
  version='8.2.13',
  source=origin(
    name='readline-8.2.tar.gz',
    url='https://mirrors.kernel.org/gnu/readline/readline-8.2.tar.gz',
    urls=('https://ftp.gnu.org/gnu/readline/readline-8.2.tar.gz',),
    sha256='0dbw02ai0z8x6d9s14pl0hnaa2g1kdxnv8qqra1fx13ay5qp3srz',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  native_inputs=(ncurses,),
  sources=_patch_series,
  phases=gnu_build_system.phases.replace('configure', (_configure_readline,)).after(
    'unpack', Phase('apply-readline-patches', (_apply_patches,))
  ),
  synopsis='GNU readline library',
  description='Readline provides command-line editing and history.',
  home_page='https://tiswww.cwru.edu/php/chet/readline/rltop.html',
  license='GPL-3.0-or-later',
)
