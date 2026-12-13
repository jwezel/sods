'''Pure base-runtime packages built with the stage-2 toolchain.'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.commencement import gnu_make
from sods.pkgs.kernel import binutils_2_42
from sods.pkgs.modern import cc_glibc, findutils_stage1, glibc
from sods.pkgs.packages.coreutils import coreutils
from sods.pkgs.phases import Phase, Shell

coreutils_pure = coreutils.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=(
    bootstrap_binaries,
    binutils_2_42,
    cc_glibc,
    glibc,
    gnu_make,
    findutils_stage1,
  ),
  phases=gnu_build_system.phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/ls" --version | grep -q "GNU coreutils" && '
          'test "$("$out/bin/echo" hi)" = hi'
        )
      ),
    ),
  ),
  configure_flags=(Text('--disable-libcap'), Text('--disable-nls')),
)

__all__ = ['coreutils_pure']

from sods.pkgs.packages.grep import grep as _grep
from sods.pkgs.packages.sed import sed as _sed
from sods.pkgs.packages.tar import tar as _tar

_BASE_INPUTS = (
  bootstrap_binaries,
  binutils_2_42,
  cc_glibc,
  glibc,
  gnu_make,
  findutils_stage1,
)

sed_pure = _sed.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=gnu_build_system.phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/sed" --version | grep -q "GNU sed" && '
          'test "$(echo x | "$out/bin/sed" s/x/y/)" = y'
        )
      ),
    ),
  ),
)

grep_pure = _grep.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_grep.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/grep" --version | grep -q "GNU grep" && '
          'test "$(echo x | "$out/bin/grep" x)" = x'
        )
      ),
    ),
  ),
  configure_flags=(Text('--disable-perl-regexp'),),
)

tar_pure = _tar.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  native_inputs=(),
  phases=_tar.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/tar" --version | grep -q "GNU tar" && '
          'mkdir -p "$TMPDIR/tar-check" && '
          'echo payload > "$TMPDIR/tar-check/file" && '
          '"$out/bin/tar" -cf "$TMPDIR/tar-check/a.tar" '
          '-C "$TMPDIR/tar-check" file && '
          '"$out/bin/tar" -tf "$TMPDIR/tar-check/a.tar" | grep -x file'
        )
      ),
    ),
  ),
)

__all__ += ['sed_pure', 'grep_pure', 'tar_pure']

from sods.pkgs.buildsystems import Shell as _Shell
from sods.pkgs.packages.bash import bash as _bash

_configure_bash_pure = _Shell(
  Text(r'''./configure --prefix="$out" --without-bash-malloc \
  CPPFLAGS='-DDEFAULT_PATH_VALUE=\"/no-such-path\" -DSTANDARD_UTILS_PATH=\"/no-such-path\" -DNON_INTERACTIVE_LOGIN_SHELLS -DSSH_SOURCE_BASHRC -DSYS_BASHRC=\"/etc/bashrc\"' \
  CFLAGS='-O2 -g' ''')
)

bash_pure = _bash.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  native_inputs=(),
  configure_flags=(),
  phases=_bash.effective_phases.replace('configure', (_configure_bash_pure,))
  .after(
    'install',
    Phase(
      'remove-build-metadata',
      (
        Shell(
          Text(
            '# The loadable-builtin sample makefile records the builder path.\n'
            'rm -f "$out/lib/bash/Makefile.inc"'
          )
        ),
      ),
    ),
  )
  .replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/bash" --version | grep -q "GNU bash" && '
          'test "$("$out/bin/bash" -c "echo $((6 * 7))")" = 42 && '
          'test "$("$out/bin/sh" -c "echo ok")" = ok'
        )
      ),
    ),
  ),
)

__all__ += ['bash_pure']

from sods.pkgs.packages.gawk import gawk as _gawk
from sods.pkgs.packages.gzip import gzip as _gzip
from sods.pkgs.packages.xz import xz as _xz
from sods.pkgs.packages.zstd import zstd as _zstd
from sods.pkgs.buildsystems import gnu_build_system as _gnu

gawk_pure = _gawk.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_gnu.phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/gawk" --version | grep -q "GNU Awk" && '
          'test "$("$out/bin/gawk" \'BEGIN { print 6 * 7 }\')" = 42'
        )
      ),
    ),
  ),
)

gzip_pure = _gzip.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_gzip.effective_phases.skip('check')
  .after(
    'install',
    Phase(
      'fix-scripts',
      (
        Shell(
          Text(
            r'''bootstrap=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-binaries-20131110=//p')
for script in "$out"/bin/zgrep "$out"/bin/zegrep "$out"/bin/zfgrep; do
  [ -e "$script" ] || continue
  chmod u+w "$script"
  sed -i "s|$bootstrap/bin/grep|grep|g" "$script"
done'''
          )
        ),
      ),
    ),
  )
  .replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/gzip" --version | grep -q "gzip" && '
          'echo payload | "$out/bin/gzip" -c | "$out/bin/gzip" -dc | grep -qx payload'
        )
      ),
    ),
  ),
)

xz_pure = _xz.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  phases=_xz.effective_phases.skip('check').replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/xz" --version | grep -q "xz" && '
          'echo payload | "$out/bin/xz" -c | "$out/bin/xz" -dc | grep -qx payload'
        )
      ),
    ),
  ),
)

zstd_pure = _zstd.override(
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  env=Map.of(CC=Text('cc')),
  phases=_zstd.effective_phases.skip('check')
  .after(
    'install',
    Phase(
      'fix-scripts',
      (
        Shell(
          Text(
            r'''bootstrap=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-binaries-20131110=//p')
for script in "$out"/bin/zstdgrep "$out"/bin/zstdless; do
  [ -e "$script" ] || continue
  chmod u+w "$script"
  sed -i "s|$bootstrap/bin/grep|grep|g" "$script"
done'''
          )
        ),
      ),
    ),
  )
  .replace(
    'check',
    (
      Shell(
        Text(
          '"$out/bin/zstd" --version | grep -q "v1.5.7" && '
          'echo payload | "$out/bin/zstd" -q -c | "$out/bin/zstd" -dc | grep -qx payload'
        )
      ),
    ),
  ),
)

__all__ += ['gawk_pure', 'gzip_pure', 'xz_pure', 'zstd_pure']

from sods.pkgs.origin import origin as _origin
from sods.pkgs.package import package as _package
from sods.pkgs.phases import Phase as _Phase

_fix_pkgconf_makefile = Shell(Text('sed -i "s/PWD/CURDIR/g" Makefile.in'))

pkgconf_pure = _package(
  name='pkgconf',
  version='3.0.7',
  source=_origin(
    name='pkgconf-3.0.7.tar.xz',
    url='https://distfiles.ariadne.space/pkgconf/pkgconf-3.0.7.tar.xz',
    sha256='02llwsmxyb4g6ccsb62i9ndp9cbsv4dq2q4ib0d376mx3i4zy9n9',
  ),
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  build_system=_gnu,
  phases=_gnu.phases.after('unpack', _Phase('fix-makefile', (_fix_pkgconf_makefile,)))
  .skip('check')
  .after(
    'install',
    _Phase(
      'install-pkg-config',
      (Shell(Text('ln -sf pkgconf "$out/bin/pkg-config"')),),
    ),
  )
  .after(
    'install-pkg-config',
    _Phase(
      'check-installed',
      (
        Shell(
          Text(
            'test -x "$out/bin/pkg-config" && '
            'test "$("$out/bin/pkgconf" --version)" = "3.0.7"'
          )
        ),
      ),
    ),
  ),
  synopsis='Package compiler and linker metadata toolkit',
  description='pkgconf provides pkg-config-compatible dependency metadata.',
  home_page='https://github.com/pkgconf/pkgconf',
  license='ISC',
)

__all__ += ['pkgconf_pure']

from sods.pkgs.modern import gcc_stage2 as _gcc_stage2
from sods.pkgs.modern import modern_sysroot as _modern_sysroot

perl_pure = _package(
  name='perl',
  version='5.38.2',
  source=_origin(
    name='perl-5.38.2.tar.gz',
    url='https://www.cpan.org/src/5.0/perl-5.38.2.tar.gz',
    sha256='0pk581zmfqj7wgsh1jlhpj4d8m1sajbs9535glybidqy8ls1b8x0',
  ),
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS + (_modern_sysroot, _gcc_stage2),
  build_system=_gnu,
  phases=_gnu.phases.skip('check')
  .after(
    'unpack',
    _Phase(
      'perl-configure',
      (
        Shell(
          Text(
            r'''sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^modern-sysroot-0=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41=//p')
compatdir="$PWD/compatlibs"
bindir="$PWD/compatbin"
mkdir compatlibs compatbin
for lib in rt dl pthread util; do
  printf 'INPUT ( libc.so.6 )\n' > "$compatdir/lib$lib.so"
done
real_ld=$(command -v ld)
bash_path=$(command -v bash)
cat > "$bindir/ld" <<EOF
#!$bash_path
newargs=
while [ \$# -gt 0 ]; do
  case "\$1" in
    -Wl,-rpath,*|-Wl,--rpath,*) shift ;;
    -rpath|-R) shift 2 || shift ;;
    *) newargs="\$newargs \$1"; shift ;;
  esac
done
exec "$real_ld" --sysroot="$sysroot" -L"$compatdir" -L"$sysroot/usr/lib" \$newargs -rpath="$glibc/lib"
EOF
chmod +x "$bindir/ld"
export PATH="$bindir:$PATH"
./Configure -des -Dprefix="$out" -Dusethreads -Dcc=cc -Dld=ld -Dman1dir=none -Dman3dir=none \
  -Dcf_time='Thu Jan  1 00:00:00 UTC 1970' -Dcf_by=sods \
  -Dcf_email=sods@example.invalid -Dmyuname="linux sods"'''
          )
        ),
      ),
    ),
  )
  .skip('configure')
  .skip('build')
  .skip('install')
  .after('perl-configure', _Phase('perl-build', (Shell(Text('make -j16')),)))
  .after('perl-build', _Phase('perl-install', (Shell(Text('make install')),)))
  .after(
    'perl-install',
    _Phase(
      'normalize-timestamps',
      (
        Shell(Text(r'''for file in "$out"/bin/perlbug "$out"/bin/perlthanks; do
  chmod u+w "$file"
  sed -i "s|^my \$config_tag1 = .*|my \$config_tag1 = '5.38.2 - Thu Jan  1 00:00:00 UTC 1970';|" "$file"
done
for file in $(find "$out/lib" -name Config_heavy.pl -o -name config.h); do
  chmod u+w "$file"
  sed -i \
    -e 's|^## Configuration time: .*|## Configuration time: Thu Jan  1 00:00:00 UTC 1970|' \
    -e "s|^cf_time=.*|cf_time='Thu Jan  1 00:00:00 UTC 1970'|" \
    -e 's|^ \* Configuration time: .*| * Configuration time: Thu Jan  1 00:00:00 UTC 1970|' \
    "$file"
done''')),
      ),
    ),
  )
  .after(
    'normalize-timestamps',
    _Phase(
      'normalize-archives',
      (
        Shell(
          Text(
            'for archive in $(find "$out" -name "*.a"); do\n'
            '  case $(head -c 8 "$archive") in\n'
            '    "!<arch>"*) chmod u+w "$archive"; ranlib -D "$archive" ;;\n'
            '  esac\n'
            'done'
          )
        ),
      ),
    ),
  )
  .after(
    'normalize-archives',
    _Phase(
      'sanitize-build-paths',
      (
        Shell(
          Text(
            r'''sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^modern-sysroot-0=//p')
gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2=//p')
binutils=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^binutils-2.42=//p')
bootstrap=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-binaries-20131110=//p')
for file in "$out"/lib/5.38.2/x86_64-linux-thread-multi/Config.pm \
            "$out"/lib/5.38.2/x86_64-linux-thread-multi/Config_heavy.pl \
            "$out"/lib/5.38.2/x86_64-linux-thread-multi/CORE/config.h; do
  [ -e "$file" ] || continue
  chmod u+w "$file"
  sed -i \
    -e "s|$sysroot||g" \
    -e "s|$gcc|/usr|g" \
    -e "s|$binutils|/usr|g" \
    -e "s|$bootstrap|/usr|g" \
    "$file"
done'''
          )
        ),
      ),
    ),
  )
  .after(
    'sanitize-build-paths',
    _Phase(
      'check-installed',
      (
        Shell(
          Text(
            'test "$("$out/bin/perl" -e \'print 6*7\')" = 42 && '
            '"$out/bin/perl" -v | head -2 | grep -q "5.38.2"'
          )
        ),
      ),
    ),
  ),
  synopsis='Perl 5',
  description='Perl interpreter used to build OpenSSL.',
)

openssl_pure = _package(
  name='openssl',
  version='3.5.9',
  source=_origin(
    name='openssl-3.5.9.tar.gz',
    url='https://www.openssl.org/source/openssl-3.5.9.tar.gz',
    sha256='16l5xgqp1ii4vffbr8ap2wqbn8jqrm6x6aflzdvhvw7fw815cgv0',
  ),
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS + (perl_pure,),
  build_system=_gnu,
  phases=_gnu.phases.skip('check')
  .after(
    'unpack',
    _Phase(
      'openssl-configure',
      (
        Shell(
          Text(r'''perl=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^perl-5.38.2=//p')
if [ -z "$perl" ]; then exit 1; fi
sed -i "1s|^#!.*|#!$perl/bin/perl|" Configure
export HASHBANGPERL="$perl/bin/perl"
export CC=cc
"$perl/bin/perl" ./config shared --prefix="$out" --libdir=lib \
  --openssldir="$out/share/openssl-3.5.9" -Wl,-rpath,"$out/lib"''')
        ),
      ),
    ),
  )
  .skip('configure')
  .skip('build')
  .skip('install')
  .after(
    'openssl-configure',
    _Phase(
      'openssl-build',
      (
        Shell(
          Text(r'''perl=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^perl-5.38.2=//p')
make PERL="$perl/bin/perl" -j16''')
        ),
      ),
    ),
  )
  .after(
    'openssl-build',
    _Phase(
      'openssl-install',
      (
        Shell(
          Text(r'''perl=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^perl-5.38.2=//p')
make PERL="$perl/bin/perl" install''')
        ),
      ),
    ),
  )
  .after(
    'openssl-install',
    _Phase(
      'check-installed',
      (
        Shell(
          Text(
            '"$out/bin/openssl" version | grep -q "3.5.9" && '
            'echo payload | "$out/bin/openssl" enc -aes-256-cbc -pbkdf2 -pass pass:x -e | '
            '"$out/bin/openssl" enc -aes-256-cbc -pbkdf2 -pass pass:x -d | grep -qx payload'
          )
        ),
      ),
    ),
  ),
  synopsis='TLS and cryptography toolkit',
  description='OpenSSL provides TLS, certificate, and cryptographic tooling.',
  home_page='https://www.openssl.org/',
  license='Apache-2.0',
)

__all__ += ['perl_pure', 'openssl_pure']

from sods.pkgs.commencement import python_3_11 as _python_3_11

python_pure = _package(
  name='python',
  version='3.11.9-stage2',
  source=_python_3_11.source,
  impure_host_toolchain=False,
  builder=bootstrap_binaries,
  inputs=_BASE_INPUTS,
  build_system=_gnu,
  env=Map.of(CC=Text('cc')),
  phases=_gnu.phases.skip('check')
  .after(
    'install',
    _Phase(
      'sanitize-build-paths',
      (
        Shell(
          Text(
            r'''bootstrap=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^bootstrap-binaries-20131110=//p')
for file in $(grep -RIl -- "$bootstrap" "$out" 2>/dev/null); do
  chmod u+w "$file"
  sed -i "s|$bootstrap|/usr|g" "$file"
done
find "$out" -type f -path '*/__pycache__/_sysconfigdata*' -delete'''
          )
        ),
      ),
    ),
  )
  .after(
    'sanitize-build-paths',
    _Phase(
      'check-installed',
      (
        Shell(
          Text('test "$("$out/bin/python3" -c "print(6*7)")" = 42'),
        ),
      ),
    ),
  ),
  configure_flags=(Text('--without-ensurepip'),),
  synopsis='Python 3.11 stage-2 build',
  description='Python interpreter built against the stage-2 glibc.',
)

__all__ += ['python_pure']
