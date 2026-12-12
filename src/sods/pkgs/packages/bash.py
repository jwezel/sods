'''GNU Bash, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.packages.ncurses import ncurses
from sods.pkgs.packages.readline import readline
from sods.pkgs.phases import Phase, Shell

_pgrp_patch = r'''Unconditionally enable PGRP_PIPE on Linux (the kernel), regardless of
the kernel version in use on the build machine.

--- configure.ac.orig	2019-01-02 09:38:44.000000000 -0500
+++ configure.ac	2019-08-15 16:40:24.271758379 -0400
@@ -1171,10 +1171,7 @@
 solaris2*)	LOCAL_CFLAGS=-DSOLARIS ;;
 lynxos*)	LOCAL_CFLAGS=-DRECYCLES_PIDS ;;
 linux*)		LOCAL_LDFLAGS=-rdynamic		 # allow dynamic loading
-		case "`uname -r`" in
-		1.*|2.[[0123]]*)	: ;;
-		*)	AC_DEFINE(PGRP_PIPE) ;;
-		esac ;;
+		AC_DEFINE(PGRP_PIPE) ;;
 netbsd*|openbsd*)	LOCAL_CFLAGS="-DDEV_FD_STAT_BROKEN" ;;
 *qnx[[67]]*)	LOCAL_LIBS="-lncurses" ;;
 *qnx*)		LOCAL_CFLAGS="-Dqnx -F -3s" LOCAL_LDFLAGS="-3s" LOCAL_LIBS="-lunix -lncurses" ;;
--- configure.orig	2019-01-02 09:43:04.000000000 -0500
+++ configure	2019-08-15 16:41:44.440155912 -0400
@@ -21723,12 +21723,8 @@
 solaris2*)	LOCAL_CFLAGS=-DSOLARIS ;;
 lynxos*)	LOCAL_CFLAGS=-DRECYCLES_PIDS ;;
 linux*)		LOCAL_LDFLAGS=-rdynamic		 # allow dynamic loading
-		case "`uname -r`" in
-		1.*|2.[0123]*)	: ;;
-		*)	printf "%s\n" "#define PGRP_PIPE 1" >>confdefs.h
- ;;
-		esac ;;
+		printf "%s\n" "#define PGRP_PIPE 1" >>confdefs.h ;;
 netbsd*|openbsd*)	LOCAL_CFLAGS="-DDEV_FD_STAT_BROKEN" ;;
 freebsd*|midnightbsd*)	LOCAL_CFLAGS='-DHEREDOC_PIPESIZE=4096' ;;
 *qnx[67]*)	LOCAL_LIBS="-lncurses" ;;
 *qnx*)		LOCAL_CFLAGS="-Dqnx -F -3s" LOCAL_LDFLAGS="-3s" LOCAL_LIBS="-lunix -lncurses" ;;
'''

_apply_bash_patches = Shell(
  Text(
    'cat > "$TMPDIR/bash-linux-pgrp-pipe.patch" <<\'BASH_PATCH\'\n'
    + _pgrp_patch
    + 'BASH_PATCH\n'
    'patch -p0 --batch < "$TMPDIR/bash-linux-pgrp-pipe.patch"\n'
    "printf '%s\\n' \"$SODS_SOURCES\" | while IFS='=' read -r name path; do\n"
    '  patch -p0 --batch < "$path"\n'
    'done'
  )
)

_patch_series = (
  origin(
    name='bash52-001',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-001',
    sha256='02iibpd3jq8p1bhdzgik8ps6gi1145vr463a82gj1hivjbp2ybzl',
  ),
  origin(
    name='bash52-002',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-002',
    sha256='1f6p1z85qh1lavdp3xikgp0bfv0vqhvgpgwmdzlywl35hwdmxk25',
  ),
  origin(
    name='bash52-003',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-003',
    sha256='1zxsi869jd90hksx3nyypgyqwrxhw2ws3r6hmk76yc1lsgdhq2ba',
  ),
  origin(
    name='bash52-004',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-004',
    sha256='04i5liw5cg6dqkdxfgazqc2jrw40bmclx3dx45bwy259pcj7g0iq',
  ),
  origin(
    name='bash52-005',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-005',
    sha256='0mykflv9qnbx3jz71l4f7isadiw9knm4qimqkwsv9cv88dafpq7c',
  ),
  origin(
    name='bash52-006',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-006',
    sha256='13265akl8w6zyrg0l7f0x6arjgqjhllcwl6lk46rl53x4mm5dq6i',
  ),
  origin(
    name='bash52-007',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-007',
    sha256='146lrwkn5wgxzs6vx34wl47g69zsxdy032k40qzi626b47ya6015',
  ),
  origin(
    name='bash52-008',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-008',
    sha256='1s5i8hcayrv25lc8fxcr431v634yx5sii53b8fmip789s0pxjjvb',
  ),
  origin(
    name='bash52-009',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-009',
    sha256='1kfk25151ka9wkmk1myf12irgcmvhsd8b0nfifvhrszah9w82npr',
  ),
  origin(
    name='bash52-010',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-010',
    sha256='1kf1jrwm30js0v3d1r2rk4x09s1pyjp70wnd1qqhf9bmkw15ww67',
  ),
  origin(
    name='bash52-011',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-011',
    sha256='1x5nkvbj6hci7gx42q7qa72hg2a9wwxh85dk79gn521ypwjmy6w3',
  ),
  origin(
    name='bash52-012',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-012',
    sha256='0b6lcwzm7v5bzjiwaz2c8n5aj77w8ckhp2vwk4v3zsdq3z70gc9g',
  ),
  origin(
    name='bash52-013',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-013',
    sha256='1rkwpibd6j2ghppfhqsva2jm4kdni6b7jpdsxdps52643gc4yjq9',
  ),
  origin(
    name='bash52-014',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-014',
    sha256='09766vqqw4ffnmysm725v35qkhp1g9j4qgqag941xvq655pj9y9y',
  ),
  origin(
    name='bash52-015',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-015',
    sha256='12im449abnq5gaqjmdxr5i38kmp02fa8l8wffad3jryvd58r0wzg',
  ),
  origin(
    name='bash52-016',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-016',
    sha256='05arb0hzmng03cr357lf6p8af0x2a1pznsd3psll03nibfy56n0m',
  ),
  origin(
    name='bash52-017',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-017',
    sha256='129cvx4gfz8n23iw1lhbknbw86fyw6vh60jqj1wj3d5pr75wwj0w',
  ),
  origin(
    name='bash52-018',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-018',
    sha256='105am94qxjc27gga4a8asvsi01090xwjfim3s16lafwjvm4xsha6',
  ),
  origin(
    name='bash52-019',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-019',
    sha256='10njgv5mrc5rhsp5lvxcbm0pnzn59a8spi2nhdasifyl1a32cp1j',
  ),
  origin(
    name='bash52-020',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-020',
    sha256='07f0wlmqjdfarp44w3gj9gdqbqm5x20rvlhpn34ngklmxcm2bz5n',
  ),
  origin(
    name='bash52-021',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-021',
    sha256='1kahfqqalcwi4m73pg3ssz6lh0kcqsqax09myac7a15d2y0vhd43',
  ),
  origin(
    name='bash52-022',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-022',
    sha256='0w74aym0g1fh48864a3qxh89f26iaq7wsbg7244c6kjr94527dbq',
  ),
  origin(
    name='bash52-023',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-023',
    sha256='1lywjqbc36j5pdzfcvnz1zy30j76aqmsm190p888av0hw815b45g',
  ),
  origin(
    name='bash52-024',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-024',
    sha256='1hq23djqbr7s9y2324jq9mxr5bwdkmgizn3zgpchbsqp054k85cp',
  ),
  origin(
    name='bash52-025',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-025',
    sha256='0x9hc4silzl4d3zw4p43i5dm7w86k50j47f87lracwfgwy3z8f2i',
  ),
  origin(
    name='bash52-026',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-026',
    sha256='1b1fhm1dsi67r8ip17s0xvx2qq31fsxc1g9n3r931dd0k9a1zvln',
  ),
  origin(
    name='bash52-027',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-027',
    sha256='0fdbhvs9dkf4knncifh98a76q4gylhyvfrffq5p9q3ag5q58jap1',
  ),
  origin(
    name='bash52-028',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-028',
    sha256='1hdacd6sssjshmry1sscdnxxfb2r51bvdyghlfjaqgc9l85phhk0',
  ),
  origin(
    name='bash52-029',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-029',
    sha256='11wrlb20w6v89b96krg0gwxipwhvrda6rq1y9f972m32gsrsqp0j',
  ),
  origin(
    name='bash52-030',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-030',
    sha256='13v9fqgim082dmvkslsr0hs793yzhsij2s91mjswsfhj1qip7zy3',
  ),
  origin(
    name='bash52-031',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-031',
    sha256='15d7rddj6spwc1fy997lxx6zvzq0zbxgf2h20mhi4wgp5nzbglf2',
  ),
  origin(
    name='bash52-032',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-032',
    sha256='05ia6yf32hjprmyyxqawhgckxs3684ikfx8xg08zfgx9xkd7g73v',
  ),
  origin(
    name='bash52-033',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-033',
    sha256='1qm2aad9mf2xah6xwchga7s5pk3v308mrv9lgh50d65d236ccgh1',
  ),
  origin(
    name='bash52-034',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-034',
    sha256='0bi38dhkkwpm2qrzp8zpykglq6gibvv2n9f8m59gwj406cxvp7w9',
  ),
  origin(
    name='bash52-035',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-035',
    sha256='1r8k34y82v02yfkgws17j7i53ybb74dqnwl2jjiv0av9z93hl6l2',
  ),
  origin(
    name='bash52-036',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-036',
    sha256='0mwhr9hfbh2czf8klbxg6nbd2g9xl9kygvgk061vird56r4kzj8m',
  ),
  origin(
    name='bash52-037',
    method='local',
    path='src/sods/pkgs/patches/bash-5.2/bash52-037',
    sha256='156sbi3srzkyxajkmhb7iigq0j4nvwnpsbw88xdsxn95a4xiqb4a',
  ),
)

_configure_bash = Shell(
  Text(r'''readline=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^readline-8.2.13=//p')
ncurses=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^ncurses-6.2.20210619=//p')
if [ -z "$readline" ] || [ -z "$ncurses" ]; then
  echo "bash needs the readline and ncurses inputs" >&2
  exit 1
fi
export CPPFLAGS="-DDEFAULT_PATH_VALUE='\"/no-such-path\"' -DSTANDARD_UTILS_PATH='\"/no-such-path\"' -DNON_INTERACTIVE_LOGIN_SHELLS -DSSH_SOURCE_BASHRC -DSYS_BASHRC='\"/etc/bashrc\"' -I$readline/include -I$ncurses/include"
export CFLAGS="-O2 -g -std=gnu89 -Wno-error=implicit-function-declaration -Wno-error=implicit-int -Wno-error=incompatible-pointer-types"
export LDFLAGS="-L$readline/lib -L$ncurses/lib -Wl,-rpath,$readline/lib -Wl,-rpath,$ncurses/lib"
./configure --prefix="$out" --without-bash-malloc --with-installed-readline''')
)

bash = package(
  name='bash',
  version='5.2.37',
  source=origin(
    name='bash-5.2.tar.gz',
    url='https://mirrors.kernel.org/gnu/bash/bash-5.2.tar.gz',
    urls=('https://ftp.gnu.org/gnu/bash/bash-5.2.tar.gz',),
    sha256='1yrjmf0mqg2q8pqphjlark0mcmgf88b0acq7bqf4gx3zvxkc2fd1',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  native_inputs=(readline, ncurses),
  sources=_patch_series,
  phases=gnu_build_system.phases.replace('configure', (_configure_bash,))
  .after('unpack', Phase('apply-bash-patches', (_apply_bash_patches,)))
  .skip('check')
  .after(
    'install',
    Phase(
      'install-sh-symlink',
      (Shell(Text('ln -sf bash "$out/bin/sh"')),),
    ),
  ),
  synopsis='The GNU Bourne-Again SHell',
  description='Bash is the GNU shell, compatible with the Bourne shell.',
  home_page='https://www.gnu.org/software/bash/',
  license='GPL-3.0-or-later',
)
