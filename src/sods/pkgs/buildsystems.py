'''Build systems as values with default phases and flags.'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import record
from sods.pkgs.phases import Phases, Phase, Shell

UNPACK_SCRIPT = Text('''if [ "${SODS_SOURCE_KIND:-tarball}" = directory ]; then
  cp -a "$src/." .
  chmod -R u+w .
else
  case "$src" in
    *.tar.lz) lzip -dc "$src" | tar xf - --strip-components=1 ;;
    *) tar xf "$src" --strip-components=1 ;;
  esac
fi''')

# Regenerate the autotools build files when the source checkout ships only
# configure.ac, matching Guix's bootstrap phase.
BOOTSTRAP_SCRIPT = Text('''if [ ! -x ./configure ] && [ -f configure.ac ]; then
  autoreconf -vif
fi''')

CONFIGURE_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
./configure --prefix="$out" "$@"''')

BUILD_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_MAKE_FLAGS
EOF
make "$@"''')

INSTALL_SCRIPT = Text('make install')

# Strip ELF files and archives the way Guix's ``strip`` phase does.  ``strip``
# is only available for host-toolchain builds; pure builds skip this.
STRIP_SCRIPT = Text(
  '''if command -v strip >/dev/null 2>&1 && command -v od >/dev/null 2>&1; then
  for directory in ${SODS_OUTPUTS:-}; do
    for subdirectory in lib lib64 libexec bin sbin; do
      [ -d "$directory/$subdirectory" ] || continue
      find "$directory/$subdirectory" -type f | while IFS= read -r file; do
        magic=$(od -An -N8 -tx1 "$file" 2>/dev/null | tr -d '[:space:]')
        case "$magic" in
          7f454c46*|213c617263683e0a)
            strip --strip-unneeded --enable-deterministic-archives "$file" \\
              2>/dev/null || true
            ;;
        esac
      done
    done
  done
fi'''
)

# Create etc/ld.so.cache for executables, as Guix's
# ``make-dynamic-linker-cache`` phase does.  The cache is only an accelerator;
# failures are not fatal.
LINKER_CACHE_SCRIPT = Text('''make_dynamic_linker_cache() {
  directory=$1
  [ -d "$directory" ] || return 0
  search=$TMPDIR/ld.so.search
  : > "$search"
  for subdirectory in bin sbin libexec; do
    [ -d "$directory/$subdirectory" ] || continue
    find "$directory/$subdirectory" -type f | while IFS= read -r file; do
      magic=$(od -An -N4 -tx1 "$file" 2>/dev/null | tr -d '[:space:]')
      [ "$magic" = 7f454c46 ] || continue
      ldd "$file" 2>/dev/null | sed -n 's/.*=> \\(\\/[^ ]*\\).*/\\1/p' || true
    done >> "$search"
  done
  [ -s "$search" ] || return 0
  sed 's#/[^/]*$##' "$search" | sort -u > "$TMPDIR/ld.so.conf"
  mkdir -p "$directory/etc"
  ldconfig -f "$TMPDIR/ld.so.conf" -C "$directory/etc/ld.so.cache" \\
    >/dev/null 2>&1 || true
}

for directory in ${SODS_OUTPUTS:-}; do
  make_dynamic_linker_cache "$directory"
done''')

# Copy licence files from the source directory into share/doc, matching
# Guix's ``install-license-files`` phase.
LICENSE_SCRIPT = Text('''for directory in ${SODS_OUTPUTS:-}; do
  target="$directory/share/doc/${SODS_PACKAGE:-package}"
  for prefix in COPYING LICENSE LICENCE License Licence license licence CopyRight Copyright; do
    for file in "./$prefix"*; do
      [ -e "$file" ] || continue
      mkdir -p "$target"
      cp -a "$file" "$target/"
    done
  done
done''')

# Compress Info files with gzip and man pages with zstd when it is available,
# then drop the generated share/info/dir index, as Guix does.  Man pages use
# a converted zstd only when the package declares it as an input, matching
# Guix's `which zstd` check without leaking the host tool into the build.
COMPRESS_DOCUMENTATION_SCRIPT = Text('''compress_man() {
  directory=$1
  [ -d "$directory/share/man" ] || return 0
  zstd_input=$(printf '%s\n' "${SODS_INPUTS:-}" |
    sed -n 's/^zstd-[^=]*=//p' | head -n 1)
  if [ -n "$zstd_input" ] && [ -x "$zstd_input/bin/zstd" ]; then
    compressor="$zstd_input/bin/zstd -19 --rm --threads ${SODS_JOBS:-1}"
    extension=.zst
  else
    compressor="gzip --best --no-name"
    extension=.gz
  fi
  echo "compressing man pages in $directory with $compressor" >&2
  find "$directory/share/man" -type f | while IFS= read -r file; do
    case "$file" in *.gz|*.zst) continue ;; esac
    case "${file##*/}" in
      *.[0-9]|*.[0-9][A-Za-z]|*.[0-9][A-Za-z][A-Za-z]) ;;
      *) continue ;;
    esac
    links=$(stat -c %h "$file" 2>/dev/null || printf '1')
    [ "$links" -gt 1 ] && continue
    $compressor "$file"
  done
  find "$directory/share/man" -type l | while IFS= read -r link; do
    target=$(readlink "$link")
    case "$target" in *.gz|*.zst) continue ;; esac
    case "${link##*/}" in
      *.[0-9]|*.[0-9][A-Za-z]|*.[0-9][A-Za-z][A-Za-z]) ;;
      *) continue ;;
    esac
    case "$target" in
      /*) absolute=$target ;;
      *) absolute=${link%/*}/$target ;;
    esac
    [ -L "$absolute" ] && continue
    rm -f "$link"
    ln -s "$target$extension" "$link$extension"
  done
}

compress_info() {
  directory=$1
  [ -d "$directory/share/info" ] || return 0
  find "$directory/share/info" -type f | while IFS= read -r file; do
    case "$file" in *.gz|*.zst) continue ;; esac
    case "${file##*/}" in
      *.info|*.info-[0-9]*) ;;
      *) continue ;;
    esac
    links=$(stat -c %h "$file" 2>/dev/null || printf '1')
    [ "$links" -gt 1 ] && continue
    gzip --best --no-name "$file"
  done
  find "$directory/share/info" -type l | while IFS= read -r link; do
    target=$(readlink "$link")
    case "$target" in *.gz|*.zst) continue ;; esac
    case "${link##*/}" in
      *.info|*.info-[0-9]*) ;;
      *) continue ;;
    esac
    case "$target" in
      /*) absolute=$target ;;
      *) absolute=${link%/*}/$target ;;
    esac
    [ -L "$absolute" ] && continue
    rm -f "$link"
    ln -s "$target.gz" "$link.gz"
  done
}

for directory in ${SODS_OUTPUTS:-}; do
  rm -f "$directory/share/info/dir"
  compress_man "$directory"
  compress_info "$directory"
done''')


@record
class BuildSystem:
  '''A named phase list plus default configure/make flags.'''

  name: str
  phases: Phases
  configure_flags: tuple[Text, ...] = ()
  make_flags: tuple[Text, ...] = ()

  def phases_for(self, overrides: Phases | None = None) -> Phases:
    '''Return the effective phases.'''
    return overrides if overrides is not None else self.phases


# Let pkg-config, the compiler, and the dynamic loader find libraries supplied
# by SODS inputs during autotools builds.
GNU_ENVIRONMENT_SCRIPT = Text('''for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib/pkgconfig lib/x86_64-linux-gnu/pkgconfig share/pkgconfig; do
    if [ -d "$prefix/$directory" ]; then
      PKG_CONFIG_PATH=${PKG_CONFIG_PATH:+$PKG_CONFIG_PATH:}$prefix/$directory
    fi
  done
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
      LIBRARY_PATH=${LIBRARY_PATH:+$LIBRARY_PATH:}$prefix/$directory
    fi
  done
  if [ -d "$prefix/include" ]; then
    CPATH=${CPATH:+$CPATH:}$prefix/include
  fi
done
export CPATH
export LD_LIBRARY_PATH
export LIBRARY_PATH
export PKG_CONFIG_PATH''')


def _gnu_phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('bootstrap', (Shell(BOOTSTRAP_SCRIPT),)),
    Phase(
      'configure',
      (Shell(GNU_ENVIRONMENT_SCRIPT), Shell(CONFIGURE_SCRIPT)),
    ),
    Phase('build', (Shell(BUILD_SCRIPT),)),
    Phase('check', (Shell(Text('make check')),)),
    Phase('install', (Shell(INSTALL_SCRIPT),)),
    Phase('strip', (Shell(STRIP_SCRIPT),)),
    Phase('make-dynamic-linker-cache', (Shell(LINKER_CACHE_SCRIPT),)),
    Phase('install-license-files', (Shell(LICENSE_SCRIPT),)),
    Phase('compress-documentation', (Shell(COMPRESS_DOCUMENTATION_SCRIPT),)),
  )


gnu_build_system = BuildSystem('gnu-build-system', _gnu_phases())

copy_build_system = BuildSystem(
  'copy-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'install',
      (Shell(Text('mkdir -p "$out"\n' 'cp -a . "$out/"\n' 'chmod -R u+w "$out"')),),
    ),
  ),
)

trivial_build_system = BuildSystem(
  'trivial-build-system',
  Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            'mkdir -p "$out"\n'
            'if [ -n "${SODS_TRIVIAL_TEXT:-}" ]; then\n'
            '  printf "%s\\n" "$SODS_TRIVIAL_TEXT" > "$out/text"\n'
            'fi'
          )
        ),
      ),
    ),
  ),
)

# Install Python projects through pip when it is available, otherwise fall back
# to setuptools' legacy setup.py installer on the host toolchain bridge.  Some
# packages also declare a ``dist`` output for source distributions built by
# Nix's Python hooks.
PYTHON_BUILD_SCRIPT = Text('''python=$(command -v python3 || command -v python)
if [ -z "$python" ]; then
  echo "python-build-system: no python interpreter found" >&2
  exit 1
fi
site="$out/lib/python$("$python" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')/site-packages"
mkdir -p "$site" "$out/bin"
if "$python" -c 'import pip' >/dev/null 2>&1; then
  "$python" -m pip install --no-deps --no-build-isolation --prefix="$out" .
else
  "$python" setup.py install --prefix="$out" --install-lib="$site" \\
    --install-scripts="$out/bin" --single-version-externally-managed \\
    --record=/dev/null
fi
if [ -n "${dist:-}" ] && [ -f setup.py ]; then
  mkdir -p "$dist"
  "$python" setup.py sdist --dist-dir="$dist"
fi''')

_PYTHON_PHASES = Phases.of(
  Phase('unpack', (Shell(UNPACK_SCRIPT),)),
  Phase('build', (Shell(PYTHON_BUILD_SCRIPT),)),
)

pyproject_build_system = BuildSystem('pyproject-build-system', _PYTHON_PHASES)

setuptools_build_system = BuildSystem('setuptools-build-system', _PYTHON_PHASES)

# Let CMake, pkg-config, the compiler, and the dynamic loader find libraries
# supplied by SODS inputs.
CMAKE_ENVIRONMENT_SCRIPT = Text('''for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib/pkgconfig lib/x86_64-linux-gnu/pkgconfig share/pkgconfig; do
    if [ -d "$prefix/$directory" ]; then
      PKG_CONFIG_PATH=${PKG_CONFIG_PATH:+$PKG_CONFIG_PATH:}$prefix/$directory
    fi
  done
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
      LIBRARY_PATH=${LIBRARY_PATH:+$LIBRARY_PATH:}$prefix/$directory
    fi
  done
  if [ -d "$prefix/include" ]; then
    CPATH=${CPATH:+$CPATH:}$prefix/include
  fi
  CMAKE_PREFIX_PATH=${CMAKE_PREFIX_PATH:+$CMAKE_PREFIX_PATH:}$prefix
done
export CMAKE_PREFIX_PATH
export CPATH
export LIBRARY_PATH
export PKG_CONFIG_PATH
export LD_LIBRARY_PATH''')

CMAKE_CONFIGURE_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
cmake -S . -B build -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_BUILD_TYPE=Release "$@"''')

cmake_build_system = BuildSystem(
  'cmake-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (Shell(CMAKE_ENVIRONMENT_SCRIPT), Shell(CMAKE_CONFIGURE_SCRIPT)),
    ),
    Phase('build', (Shell(Text('cmake --build build')),)),
    Phase('install', (Shell(Text('cmake --install build')),)),
  ),
)

# Let pkg-config and the dynamic loader find libraries supplied by SODS
# inputs.  Meson discovers dependencies through pkg-config rather than the
# compiler's default search paths.
MESON_ENVIRONMENT_SCRIPT = Text('''for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib/pkgconfig lib/x86_64-linux-gnu/pkgconfig share/pkgconfig; do
    if [ -d "$prefix/$directory" ]; then
      PKG_CONFIG_PATH=${PKG_CONFIG_PATH:+$PKG_CONFIG_PATH:}$prefix/$directory
    fi
  done
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
    fi
  done
done
export PKG_CONFIG_PATH
export LD_LIBRARY_PATH''')

MESON_CONFIGURE_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
meson setup build --prefix="$out" --buildtype=release --libdir=lib "$@"''')

meson_build_system = BuildSystem(
  'meson-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (Shell(MESON_ENVIRONMENT_SCRIPT), Shell(MESON_CONFIGURE_SCRIPT)),
    ),
    Phase('build', (Shell(Text('meson compile -C build')),)),
    Phase('install', (Shell(Text('meson install -C build')),)),
  ),
)

cargo_build_system = BuildSystem(
  'cargo-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('build', (Shell(Text('cargo build --release --offline')),)),
    Phase(
      'install',
      (
        Shell(
          Text(
            'mkdir -p "$out/bin"\n'
            'for binary in target/release/*; do\n'
            '  if [ -f "$binary" ] && [ -x "$binary" ]; then\n'
            '    cp "$binary" "$out/bin/"\n'
            '  fi\n'
            'done'
          )
        ),
      ),
    ),
  ),
)

haskell_build_system = BuildSystem(
  'haskell-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('build', (Shell(Text('cabal v2-build')),)),
    Phase(
      'install',
      (Shell(Text('cabal v2-install --prefix="$out" --overwrite-policy=always')),),
    ),
  ),
)

__all__ = [
  'BuildSystem',
  'cargo_build_system',
  'cmake_build_system',
  'copy_build_system',
  'gnu_build_system',
  'haskell_build_system',
  'meson_build_system',
  'pyproject_build_system',
  'setuptools_build_system',
  'trivial_build_system',
]
