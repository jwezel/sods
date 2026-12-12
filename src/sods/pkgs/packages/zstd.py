'''Zstandard 1.5.6, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

_make_variables = (
  'CC="${CC:-gcc}" '
  'prefix="$out" '
  'libdir="$lib/lib" '
  'includedir="$lib/include" '
  'PCLIBDIR=lib '
  'PCINCDIR=include '
  'HAVE_LZMA=0 '
  'HAVE_LZ4=0 '
  'HAVE_ZLIB=0'
)

_build_zstd = Shell(Text(f'make -j"${{SODS_JOBS:-1}}" {_make_variables}'))

_check_zstd = Shell(Text(f'make check -j"${{SODS_JOBS:-1}}" {_make_variables}'))

_install_zstd = Shell(Text(f'make install {_make_variables}'))

# Guix makes the helper scripts independent of a particular $PATH.
_patch_command_file_names = Shell(Text('''grep_path=$(command -v grep)
sed -i \\
  -e "s|:-grep|:-$grep_path|g" \\
  -e "s|:-zstdcat|:-$out/bin/zstdcat|g" \\
  programs/zstdgrep
sed -i -e "s|zstdcat|$out/bin/zstdcat|g" programs/zstdless'''))

# Move the static library to its own output and retarget the pkg-config file at
# the shared-library output, as Guix does.
_adjust_library_locations = Shell(Text('''mkdir -p "$static/lib"
for archive in "$lib"/lib/*.a; do
  [ -e "$archive" ] || continue
  cp -a "$archive" "$static/lib/$(basename "$archive")"
  rm "$archive"
done
pc="$lib/lib/pkgconfig/libzstd.pc"
if [ -f "$pc" ]; then
  sed -i "s|^prefix=.*|prefix=$lib/|" "$pc"
fi'''))

zstd = package(
  name='zstd',
  version='1.5.7',
  source=origin(
    name='zstd-1.5.7.tar.gz',
    url='https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz',
    sha256='18vgkvh7w6zw4jn2aj1mp0yv98m4fk52ay6da0wh4pm194gyaczb',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  outputs=('out', 'lib', 'static'),
  phases=gnu_build_system.phases.skip('configure')
  .replace('build', (_build_zstd,))
  .replace('check', (_check_zstd,))
  .replace('install', (_install_zstd,))
  .after('unpack', Phase('patch-command-file-names', (_patch_command_file_names,)))
  .after('install', Phase('adjust-library-locations', (_adjust_library_locations,))),
  synopsis='Zstandard real-time compression algorithm',
  description='Zstandard is a fast lossless compression algorithm and toolset.',
  home_page='https://facebook.github.io/zstd/',
  license='BSD-3-Clause',
)
