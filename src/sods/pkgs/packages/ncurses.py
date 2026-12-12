'''GNU ncurses, converted from Guix (wide-character build).'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

_rollup_patch = origin(
  name='ncurses-6.2-20210619-patch.sh.bz2',
  url='https://invisible-mirror.net/archives/ncurses/6.2/'
  'ncurses-6.2-20210619-patch.sh.bz2',
  sha256='1b6522cvi4066bgh9lp93q8lk93zcjjssvnw1512z447xvazy2y6',
)

# Guix patches the release tarball up to 20210619 with the upstream rollup
# script.  The script patches itself with `patch -p1 -i $0`.
_apply_rollup_patch = Shell(
  Text(
    '''rollup=$(printf '%s\\n' "$SODS_SOURCES" | sed -n 's/^ncurses-6.2-20210619-patch.sh.bz2=//p')
if [ -z "$rollup" ]; then
  echo "ncurses needs the rollup patch" >&2
  exit 1
fi
bzip2 -dc "$rollup" > "$TMPDIR/rollup-patch.sh"
sh "$TMPDIR/rollup-patch.sh"'''
  )
)

# Do not retain references to the doc output (or a bootstrap shell) from the
# installed ncursesw6-config script, as in Guix.
_remove_unneeded_shebang = Shell(Text('''sed -i \\
  -e '1s|^#!@SHELL@$|# No shebang here, use /bin/sh!|' \\
  -e 's|@SHELL@ $0|$0|g' \\
  -e 's|^mandir=.*$|mandir=share/man|' \\
  misc/ncurses-config.in'''))

_configure_ncurses = Shell(Text('''./configure --prefix="$out" \\
  --mandir="$doc/share/man" \\
  --with-shared --without-debug --enable-widec \\
  --without-cxx-binding --without-ada \\
  --enable-pc-files --with-pkg-config-libdir="$out/lib/pkgconfig" \\
  --includedir="$out/include" --enable-overwrite \\
  cf_cv_ld_searchpath=/no-ld-searchpath \\
  LDFLAGS="-Wl,-rpath,$out/lib"'''))

# Guix creates non-wide compatibility links backed by the wide libraries.
_link_wide_libraries = Shell(Text('''cd "$out/lib"
for lib in curses ncurses form panel menu; do
  if [ -f "lib${lib}w.so.6" ]; then
    ln -sf "lib${lib}w.so.6" "lib${lib}.so.6"
  fi
  if [ -f "lib${lib}w.a" ]; then
    ln -sf "lib${lib}w.a" "lib${lib}.a"
  fi
  if [ -f "lib${lib}w.so" ]; then
    printf 'INPUT (-l%sw)\\n' "$lib" > "lib${lib}.so"
  fi
done'''))

_reset_gzip_timestamps = Shell(Text('''for directory in ${SODS_OUTPUTS:-}; do
  find "$directory" -type f \\( -name '*.gz' -o -name '*.tgz' \\) |
    while IFS= read -r file; do
      magic=$(od -An -N2 -tx1 "$file" 2>/dev/null | tr -d '[:space:]')
      [ "$magic" = 1f8b ] || continue
      chmod u+w "$file"
      printf '\\0\\0\\0\\0' | dd of="$file" bs=1 seek=4 conv=notrunc 2>/dev/null || true
    done
done'''))

ncurses = package(
  name='ncurses',
  version='6.2.20210619',
  source=origin(
    name='ncurses-6.2.tar.gz',
    url='https://mirrors.kernel.org/gnu/ncurses/ncurses-6.2.tar.gz',
    urls=('https://ftp.gnu.org/gnu/ncurses/ncurses-6.2.tar.gz',),
    sha256='17bcm2z1rdx5gmzj5fb8cp7f28aw5b4g2z4qvvqg3yg0fq66wc1h',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  sources=(_rollup_patch,),
  outputs=('out', 'doc'),
  phases=gnu_build_system.phases.replace('configure', (_configure_ncurses,))
  .skip('check')
  .skip('make-dynamic-linker-cache')
  .after('unpack', Phase('apply-rollup-patch', (_apply_rollup_patch,)))
  .after(
    'apply-rollup-patch',
    Phase('remove-unneeded-shebang', (_remove_unneeded_shebang,)),
  )
  .after('install', Phase('link-wide-libraries', (_link_wide_libraries,)))
  .before(
    'compress-documentation',
    Phase('reset-gzip-timestamps', (_reset_gzip_timestamps,)),
  ),
  synopsis='Terminal emulation (termcap, terminfo) library',
  description='GNU ncurses provides terminal-independent text interfaces.',
  home_page='https://www.gnu.org/software/ncurses/',
  license='X11',
)
