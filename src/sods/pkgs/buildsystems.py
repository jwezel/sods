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
    *.tar.lz) lzip -dc "$src" | tar xf - ;;
    *.zip)
      unzip -q "$src"
      chmod -R u+w .
      ;;
    *) tar xf "$src" ;;
  esac
fi
if [ -n "${SODS_SOURCE_ROOT:-}" ] && [ -d "$SODS_SOURCE_ROOT" ]; then
  cd "$SODS_SOURCE_ROOT"
else
  # Nix keeps the archive's top-level directory and enters the declared
  # source root (for example ``admin/runit-2.3.1``) relative to the unpack
  # directory; stripping components breaks such roots.  Otherwise enter the
  # single directory the source produced, so a source root synthesized from
  # postPatch/postUnpack (relative to that directory) also resolves.
  count=0
  found=
  for entry in *; do
    if [ -d "$entry" ]; then
      count=$((count + 1))
      found=$entry
    fi
  done
  if [ "$count" -eq 1 ]; then
    cd "$found"
  fi
  if [ -n "${SODS_SOURCE_ROOT:-}" ]; then
    if [ -d "$SODS_SOURCE_ROOT" ]; then
      cd "$SODS_SOURCE_ROOT"
    else
      echo "unpack: source root not found: $SODS_SOURCE_ROOT" >&2
      exit 1
    fi
  fi
fi
# Store paths carry mtime 1 (1970), and cp -a preserves it.  zip-producing
# builds (setuptools sdist/wheel) reject timestamps before 1980, so pin the
# unpacked sources to SOURCE_DATE_EPOCH (defaulting to the ZIP floor).
find . -exec touch -h -d "@${SOURCE_DATE_EPOCH:-315532800}" {} +''')

# Regenerate the autotools build files when the source checkout ships only
# configure.ac/configure.in (older autotools releases), matching Guix's
# bootstrap phase.  Sources whose configure.ac
# lives outside the standard m4 search path (SWIG keeps its macros in
# Tools/config and bootstraps with aclocal -I Tools/config through
# autogen.sh) need that project script instead; Nixpkgs runs it in
# preConfigure for such packages, so fall back to it when plain autoreconf
# fails.
BOOTSTRAP_SCRIPT = Text(
  '''if [ ! -x ./configure ] && { [ -f configure.ac ] || [ -f configure.in ]; }; then
  if ! autoreconf -vif; then
    if [ ! -f ./autogen.sh ]; then
      echo 'bootstrap: autoreconf failed and no autogen.sh is available' >&2
      exit 1
    fi
    echo 'bootstrap: autoreconf failed; running autogen.sh' >&2
    if [ -x ./autogen.sh ]; then ./autogen.sh; else sh ./autogen.sh; fi
  fi
fi'''
)

# Plain Makefile packages have no configure script; match Nixpkgs' configure
# phase, which only runs configure when one exists.
CONFIGURE_SCRIPT = Text('''if [ -x ./configure ]; then
  set --
  while IFS= read -r flag; do
    if [ -n "$flag" ]; then
      while :; do
        case "$flag" in
          *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
          *) break ;;
        esac
      done
      set -- "$@" "$flag"
    fi
  done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
  ./configure --prefix="$out" "$@"
fi''')

BUILD_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_MAKE_FLAGS
EOF
make -j"${SODS_JOBS:-1}" "$@"''')

# Nixpkgs recipes pass ``installFlags`` to ``make install`` (glibc sets
# ``sysconfdir=$(out)/etc`` so its sysconf files land in the output instead of
# the read-only sandbox ``/etc``).  Expand ``@OUT@`` the same way configure
# flags are expanded.
INSTALL_SCRIPT = Text('''set --
for flags in "$SODS_MAKE_FLAGS" "$SODS_INSTALL_FLAGS"; do
  while IFS= read -r flag; do
    if [ -n "$flag" ]; then
      while :; do
        case "$flag" in
          *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
          *) break ;;
        esac
      done
      set -- "$@" "$flag"
    fi
  done <<EOF
$flags
EOF
done
make install "$@"''')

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


# Copy font files from the unpacked source into the same share/fonts layout as
# Nixpkgs' ``installFonts`` setup hook.  Font recipes carry no build system;
# their ``preInstall`` hook is the whole installation step.
FONT_INSTALL_SCRIPT = Text('''rm -rf __MACOSX
install_font() {
  extension=$1
  destination=$2
  find . -iname "*.$extension" -print0 | xargs -0 -r install -m644 -D -t "$destination"
}
if [ "${dontInstallFonts:-}" != 1 ]; then
  install_font ttf "$out/share/fonts/truetype"
  install_font ttc "$out/share/fonts/truetype"
  install_font otf "$out/share/fonts/opentype"
  install_font otc "$out/share/fonts/opentype"
  install_font pfa "$out/share/fonts/type1"
  install_font pfb "$out/share/fonts/type1"
  install_font pfm "$out/share/fonts/type1"
  install_font afm "$out/share/fonts/type1"
  install_font bdf "$out/share/fonts/misc"
  install_font pcf "$out/share/fonts/misc"
  install_font otb "$out/share/fonts/misc"
  install_font pcf.gz "$out/share/fonts/misc"
  install_font psf "$out/share/consolefonts"
  install_font psfu "$out/share/consolefonts"
fi
# Only install web fonts when the package declares a ``webfont`` output.
# Recipes without that output ship web fonts in the source archive but
# install only the desktop font files (for example league-gothic).
if [ -n "${webfont:-}" ] && [ "${dontInstallWebfonts:-}" != 1 ]; then
  install_font woff "$webfont/share/fonts/woff"
  install_font woff2 "$webfont/share/fonts/woff2"
fi''')


# ``fetchMavenArtifact`` packages install a prebuilt jar fetched from a Maven
# repository into ``share/java``; there is no source tree to configure or make.
JAR_INSTALL_SCRIPT = Text('''mkdir -p "$out/share/java"
ln -s "$src" "$out/share/java/$(basename "$src")"''')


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


# Expose Python packages supplied by SODS inputs through PYTHONPATH so
# Python-based build tools (for example docutils' rst2man) and Python build
# backends can import their dependencies.
PYTHON_ENVIRONMENT_SCRIPT = Text('''for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in "$prefix"/lib/python*/site-packages "$prefix"/lib/python*/dist-packages; do
    if [ -d "$directory" ]; then
      PYTHONPATH=${PYTHONPATH:+$PYTHONPATH:}$directory
    fi
  done
done
export PYTHONPATH''')


# Python projects with native extensions compile C code and need the compiler
# and compiler search paths to find libraries and headers from SODS inputs.
PYTHON_BUILD_ENVIRONMENT_SCRIPT = Text(PYTHON_ENVIRONMENT_SCRIPT.value + '''
for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      # Shared-library Python interpreters (built with --enable-shared) need
      # their own libpython on the loader path; skip any foreign libc.so.6 so
      # host tools keep using the host dynamic loader.
      if [ ! -e "$prefix/$directory/libc.so.6" ]; then
        LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
      fi
      LIBRARY_PATH=${LIBRARY_PATH:+$LIBRARY_PATH:}$prefix/$directory
    fi
  done
  if [ -d "$prefix/include" ]; then
    CPATH=${CPATH:+$CPATH:}$prefix/include
  fi
done
export LD_LIBRARY_PATH LIBRARY_PATH CPATH''')


# Let pkg-config, the compiler, and the dynamic loader find libraries supplied
# by SODS inputs during autotools builds.
GNU_ENVIRONMENT_SCRIPT = Text(PYTHON_ENVIRONMENT_SCRIPT.value + '''
# Perl modules supplied by SODS inputs are found through PERL5LIB.  This also
# covers autotools packages that use perl scripts (for example intltool needs
# XML::Parser and gtk-doc needs its perl helpers).
add_perl5lib() {
  case ":${PERL5LIB:-}:" in
    *":$1:"*) ;;
    *) PERL5LIB=${PERL5LIB:+$PERL5LIB:}$1 ;;
  esac
}
for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  base="$prefix/lib/perl5"
  if [ -d "$base" ]; then
    add_perl5lib "$base"
    # Add only versioned, site/vendor and architecture library roots.  Adding
    # every module subdirectory would put e.g. ``5.42.3/Net`` on @INC and let
    # ``Net/Config.pm`` shadow the core ``Config.pm`` for Module::Build.
    for directory in $(find "$base" -mindepth 1 -maxdepth 3 -type d \\( -name 'site_perl' -o -name 'vendor_perl' -o -name '[0-9]*' -o -name '*-*' \\) 2>/dev/null | sort); do
      add_perl5lib "$directory"
    done
    # Nixpkgs propagates perl module dependencies through the build
    # environment; in SODS each module records its full PERL5LIB closure so
    # consumers that only declare the direct input still find transitive
    # modules such as ExtUtils::Config.
    if [ -f "$base/.sods-perl5lib" ]; then
      while IFS= read -r directory; do
        [ -n "$directory" ] && add_perl5lib "$directory"
      done < "$base/.sods-perl5lib"
    fi
  fi
done
export PERL5LIB
export PERL_MM_USE_DEFAULT=1
for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib/pkgconfig lib/x86_64-linux-gnu/pkgconfig share/pkgconfig; do
    if [ -d "$prefix/$directory" ]; then
      PKG_CONFIG_PATH=${PKG_CONFIG_PATH:+$PKG_CONFIG_PATH:}$prefix/$directory
    fi
  done
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      # Never put a C library input on the runtime loader path: host tools
      # such as /bin/sh start with the host dynamic loader, which cannot load
      # a foreign libc.so.6 (undefined symbol: __pointer_chk_guard,
      # version GLIBC_PRIVATE).  The compile-time search path keeps it.
      if [ ! -e "$prefix/$directory/libc.so.6" ]; then
        LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
      fi
      LIBRARY_PATH=${LIBRARY_PATH:+$LIBRARY_PATH:}$prefix/$directory
    fi
  done
  if [ -d "$prefix/include" ]; then
    CPATH=${CPATH:+$CPATH:}$prefix/include
  fi
  if [ -d "$prefix/share/aclocal" ]; then
    ACLOCAL_PATH=${ACLOCAL_PATH:+$ACLOCAL_PATH:}$prefix/share/aclocal
  fi
  for directory in "$prefix/share/xml" "$prefix/xml/dtd" "$prefix/xml/xsl"; do
    [ -d "$directory" ] || continue
    for catalog in $(find "$directory" -name catalog.xml); do
      XML_CATALOG_FILES=${XML_CATALOG_FILES:+$XML_CATALOG_FILES }$catalog
    done
  done
done
# The Nix importer treats pkg-config as a host-provided build tool, so its
# Autoconf macros (pkg.m4) never arrive as SODS inputs.  An automake supplied
# by SODS inputs searches only its own prefix for macros, so expose the host
# macro directory when the host-toolchain sandbox mounts /usr; pure sandboxes
# have no /usr and leave ACLOCAL_PATH unchanged.
for directory in /usr/share/aclocal /usr/local/share/aclocal; do
  if [ -d "$directory" ]; then
    ACLOCAL_PATH=${ACLOCAL_PATH:+$ACLOCAL_PATH:}$directory
  fi
done
export ACLOCAL_PATH
# An empty initial value prevents libxml2 tools from consulting the host
# ``/etc/xml/catalog``; inputs contribute their own catalog.xml files above,
# matching Nixpkgs' find-xml-catalogs setup hook.
XML_CATALOG_FILES=${XML_CATALOG_FILES:-}
export XML_CATALOG_FILES
export CPATH
export LD_LIBRARY_PATH
export LIBRARY_PATH
export PKG_CONFIG_PATH''')


def _gnu_phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'bootstrap',
      (
        Shell(GNU_ENVIRONMENT_SCRIPT),
        Shell(BOOTSTRAP_SCRIPT),
      ),
    ),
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


# Some GNU recipes configure in a separate build directory created by a
# Nixpkgs ``preConfigure`` hook (glibc: ``mkdir build; cd build`` and a
# ``../configure`` configure script).  The source tree then holds no Makefile,
# so configure, build, check, and install operate on ``build`` (``make -C
# build``) while unpack, bootstrap, and the trailing phases stay at the source
# root.
GNU_OUT_OF_TREE_CONFIGURE_SCRIPT = Text('''if [ -x ./configure ]; then
  mkdir -p build
  set --
  while IFS= read -r flag; do
    if [ -n "$flag" ]; then
      while :; do
        case "$flag" in
          *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
          *) break ;;
        esac
      done
      set -- "$@" "$flag"
    fi
  done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
  (cd build && ../configure --prefix="$out" "$@")
fi''')

GNU_OUT_OF_TREE_BUILD_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_MAKE_FLAGS
EOF
make -C build -j"${SODS_JOBS:-1}" "$@"''')

GNU_OUT_OF_TREE_CHECK_SCRIPT = Text('make -C build check')

GNU_OUT_OF_TREE_INSTALL_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then
    while :; do
      case "$flag" in
        *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
        *) break ;;
      esac
    done
    set -- "$@" "$flag"
  fi
done <<EOF
$SODS_INSTALL_FLAGS
EOF
make -C build install "$@"''')


def _gnu_out_of_tree_phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('bootstrap', (Shell(BOOTSTRAP_SCRIPT),)),
    Phase(
      'configure',
      (Shell(GNU_ENVIRONMENT_SCRIPT), Shell(GNU_OUT_OF_TREE_CONFIGURE_SCRIPT)),
    ),
    Phase('build', (Shell(GNU_OUT_OF_TREE_BUILD_SCRIPT),)),
    Phase('check', (Shell(GNU_OUT_OF_TREE_CHECK_SCRIPT),)),
    Phase('install', (Shell(GNU_OUT_OF_TREE_INSTALL_SCRIPT),)),
    Phase('strip', (Shell(STRIP_SCRIPT),)),
    Phase('make-dynamic-linker-cache', (Shell(LINKER_CACHE_SCRIPT),)),
    Phase('install-license-files', (Shell(LICENSE_SCRIPT),)),
    Phase('compress-documentation', (Shell(COMPRESS_DOCUMENTATION_SCRIPT),)),
  )


gnu_out_of_tree_build_system = BuildSystem(
  'gnu-out-of-tree-build-system', _gnu_out_of_tree_phases()
)


# OpenSSL recipes ship a perl ``Configure`` script (capital C) rather than an
# autotools ``configure`` script.  Configure takes the build target on its
# command line and the generated Makefile installs libraries, headers, and
# tools with ``install_sw install_ssldirs``; the default ``install`` target
# also rebuilds the HTML manual, which takes minutes and no generated SODS
# package splits documentation into its own output.
_OPENSSL_PERL_FUNCTION = '''sods_openssl_perl() {
  root=$(printf '%s\\n' "${SODS_INPUTS:-}" |
    sed -n 's/^perl=//p; s/^perl-[0-9][0-9.]*=//p' | head -n 1)
  if [ -n "$root" ] && [ -x "$root/bin/perl" ]; then
    printf '%s\\n' "$root/bin/perl"
    return 0
  fi
  command -v perl
}'''

OPENSSL_CONFIGURE_SCRIPT = Text(_OPENSSL_PERL_FUNCTION + '''
perl=$(sods_openssl_perl)
if [ -z "$perl" ]; then
  echo "openssl-build-system: no perl interpreter found" >&2
  exit 1
fi
if [ ! -f ./Configure ]; then
  echo "openssl-build-system: source has no Configure script" >&2
  exit 1
fi
case $(uname -m 2>/dev/null || echo x86_64) in
  x86_64|amd64) target=linux-x86_64 ;;
  aarch64|arm64) target=linux-aarch64 ;;
  armv5*|armv6*|armv7*) target=linux-armv4 ;;
  i386|i486|i586|i686) target=linux-elf ;;
  ppc64) target=linux-ppc64 ;;
  ppc64le) target=linux-ppc64le ;;
  riscv64) target=linux64-riscv64 ;;
  s390x) target=linux64-s390x ;;
  *)
    echo "openssl-build-system: unsupported machine: $(uname -m)" >&2
    exit 1
    ;;
esac
set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then
    while :; do
      case "$flag" in
        *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
        *) break ;;
      esac
    done
    set -- "$@" "$flag"
  fi
done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
"$perl" ./Configure "$target" --prefix="$out" --libdir=lib \\
  --openssldir=etc/ssl shared "$@"''')

OPENSSL_BUILD_SCRIPT = Text(_OPENSSL_PERL_FUNCTION + '''
perl=$(sods_openssl_perl)
if [ -z "$perl" ]; then
  echo "openssl-build-system: no perl interpreter found" >&2
  exit 1
fi
set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_MAKE_FLAGS
EOF
make -j"${SODS_JOBS:-1}" PERL="$perl" "$@"''')

OPENSSL_INSTALL_SCRIPT = Text(_OPENSSL_PERL_FUNCTION + '''
perl=$(sods_openssl_perl)
if [ -z "$perl" ]; then
  echo "openssl-build-system: no perl interpreter found" >&2
  exit 1
fi
set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
done <<EOF
$SODS_MAKE_FLAGS
EOF
make PERL="$perl" install_sw install_ssldirs "$@"''')

openssl_build_system = BuildSystem(
  'openssl-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (Shell(GNU_ENVIRONMENT_SCRIPT), Shell(OPENSSL_CONFIGURE_SCRIPT)),
    ),
    Phase('build', (Shell(OPENSSL_BUILD_SCRIPT),)),
    Phase('install', (Shell(OPENSSL_INSTALL_SCRIPT),)),
  ),
)

# CPAN-style perl modules configure with ``perl Makefile.PL`` (ExtUtils::
# MakeMaker) or ``perl Build.PL`` (Module::Build) instead of an autotools
# ``configure`` script.  Dependencies are found through the ``PERL5LIB``
# exported by ``GNU_ENVIRONMENT_SCRIPT`` for every input's ``lib/perl5`` tree
# and are installed into the package's own output through ``INSTALL_BASE``.
# The Nixpkgs perl builder uses the same ``buildPerlPackage`` conventions.
_PERL_INTERPRETER_FUNCTION = '''sods_perl() {
  root=$(printf '%s\\n' "${SODS_INPUTS:-}" |
    sed -n 's/^perl=//p; s/^perl-[0-9][0-9.]*=//p' | head -n 1)
  if [ -n "$root" ] && [ -x "$root/bin/perl" ]; then
    printf '%s\\n' "$root/bin/perl"
    return 0
  fi
  command -v perl
}'''

PERL_ENVIRONMENT_SCRIPT = Text(GNU_ENVIRONMENT_SCRIPT.value)

PERL_CONFIGURE_SCRIPT = Text(_PERL_INTERPRETER_FUNCTION + '''
perl=$(sods_perl || true)
if [ -z "$perl" ]; then
  echo "perl-build-system: no perl interpreter found" >&2
  exit 1
fi
set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then
    while :; do
      case "$flag" in
        *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
        *) break ;;
      esac
    done
    set -- "$@" "$flag"
  fi
done <<EOF
$SODS_CONFIGURE_FLAGS
EOF
if [ -f Makefile.PL ]; then
  "$perl" Makefile.PL INSTALL_BASE="$out" "$@"
elif [ -f Build.PL ]; then
  "$perl" Build.PL --install_base "$out" "$@"
else
  echo "perl-build-system: source has no Makefile.PL or Build.PL" >&2
  exit 1
fi''')

PERL_BUILD_SCRIPT = Text(_PERL_INTERPRETER_FUNCTION + '''
perl=$(sods_perl || true)
if [ -z "$perl" ]; then
  echo "perl-build-system: no perl interpreter found" >&2
  exit 1
fi
if [ -f Build ] && [ ! -f Makefile ]; then
  "$perl" Build
else
  set --
  while IFS= read -r flag; do
    if [ -n "$flag" ]; then set -- "$@" "$flag"; fi
  done <<EOF
$SODS_MAKE_FLAGS
EOF
  make -j"${SODS_JOBS:-1}" "$@"
fi''')

PERL_CHECK_SCRIPT = Text(_PERL_INTERPRETER_FUNCTION + '''
perl=$(sods_perl || true)
if [ -z "$perl" ]; then
  echo "perl-build-system: no perl interpreter found" >&2
  exit 1
fi
if [ -f Build ] && [ ! -f Makefile ]; then
  "$perl" Build test
else
  make test
fi''')

PERL_INSTALL_SCRIPT = Text(_PERL_INTERPRETER_FUNCTION + '''
perl=$(sods_perl || true)
if [ -z "$perl" ]; then
  echo "perl-build-system: no perl interpreter found" >&2
  exit 1
fi
if [ -f Build ] && [ ! -f Makefile ]; then
  "$perl" Build install
else
  make install
fi
# Record the library roots of this package's declared inputs so downstream
# perl packages inherit transitive dependencies the way Nixpkgs propagates
# them through the build environment.  Only declared inputs are recorded:
# copying the expanded PERL5LIB would reference store paths the package does
# not declare and fail output closure validation.
mkdir -p "$out/lib/perl5"
for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  base="$prefix/lib/perl5"
  if [ -d "$base" ]; then
    printf '%s\\n' "$base"
    find "$base" -mindepth 1 -maxdepth 3 -type d \\( -name 'site_perl' -o -name 'vendor_perl' -o -name '[0-9]*' -o -name '*-*' \\) 2>/dev/null
  fi
done | sort -u > "$out/lib/perl5/.sods-perl5lib"''')

perl_build_system = BuildSystem(
  'perl-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (Shell(PERL_ENVIRONMENT_SCRIPT), Shell(PERL_CONFIGURE_SCRIPT)),
    ),
    Phase('build', (Shell(PERL_BUILD_SCRIPT),)),
    Phase('check', (Shell(PERL_CHECK_SCRIPT),)),
    Phase('install', (Shell(PERL_INSTALL_SCRIPT),)),
    Phase('strip', (Shell(STRIP_SCRIPT),)),
  ),
)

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

# Ruby gems are tar archives holding ``metadata.gz`` and ``data.tar.gz``; the
# data archive contains the gem's ``lib`` and ``bin`` trees.  Pure Ruby gems
# need no compilation: their library files are installed into
# ``lib/ruby/site_ruby`` and executables become wrappers that add every SODS
# input's site_ruby directory to ``RUBYLIB`` and run the gem under the ruby
# interpreter supplied by an input.
RUBY_GEM_UNPACK_SCRIPT = Text('''if [ "${SODS_SOURCE_KIND:-tarball}" = directory ]; then
  cp -a "$src/." .
  chmod -R u+w .
else
  archive=$(mktemp -d)
  tar -xf "$src" -C "$archive"
  if [ -f "$archive/data.tar.gz" ]; then
    tar -xzf "$archive/data.tar.gz" -C .
  else
    cp -a "$archive/." .
  fi
  chmod -R u+w .
  rm -rf "$archive"
fi
if [ -n "${SODS_SOURCE_ROOT:-}" ]; then
  cd "$SODS_SOURCE_ROOT"
fi''')

RUBY_GEM_INSTALL_SCRIPT = Text('''ruby=$(printf '%s\\n' "${SODS_INPUTS:-}" |
  sed -n 's/^ruby=//p' | head -n 1)
if [ -n "$ruby" ] && [ ! -x "$ruby/bin/ruby" ]; then
  ruby=''
fi
if [ -z "$ruby" ]; then
  ruby=$(command -v ruby || true)
  if [ -n "$ruby" ]; then
    ruby=$(dirname "$(dirname "$ruby")")
  fi
fi
mkdir -p "$out/lib/ruby/site_ruby" "$out/bin"
if [ -d lib ]; then
  cp -a lib/. "$out/lib/ruby/site_ruby/"
  # Executables commonly resolve their library relative to ``bin/../lib``.
  # Expose the gem's top-level library entries there as well as under the
  # site_ruby directory used by RUBYLIB.
  for entry in "$out/lib/ruby/site_ruby"/*; do
    [ -e "$entry" ] || continue
    name=${entry##*/}
    [ "$name" = ruby ] && continue
    if [ ! -e "$out/lib/$name" ]; then
      ln -s "ruby/site_ruby/$name" "$out/lib/$name"
    fi
  done
fi
# Gems ship root-level ``data/`` archives and locate them relative to their
# nested lib files; under the site_ruby layout that relative path resolves to
# ``lib/ruby/data``.
if [ -d data ]; then
  mkdir -p "$out/lib/ruby"
  cp -a data "$out/lib/ruby/"
fi
# Gems built with Bundler place executables in ``bin/`` or ``exe/``; wrap
# both layouts so the command names are available under ``$out/bin``.
if [ -d bin ] || [ -d exe ]; then
  mkdir -p "$out/libexec"
  rubylib=''
  rubypath=''
  ldlibpath=''
  for entry in ${SODS_INPUTS:-}; do
    prefix=${entry#*=}
    if [ -d "$prefix/lib/ruby/site_ruby" ]; then
      rubylib=${rubylib:+$rubylib:}$prefix/lib/ruby/site_ruby
    fi
    if [ -d "$prefix/bin" ]; then
      rubypath=${rubypath:+$rubypath:}$prefix/bin
    fi
    for directory in "$prefix/lib" "$prefix/lib64"; do
      if [ -d "$directory" ]; then
        ldlibpath=${ldlibpath:+$ldlibpath:}$directory
      fi
    done
  done
  rubylib=${rubylib:+$rubylib:}$out/lib/ruby/site_ruby
  interpreter=ruby
  if [ -n "$ruby" ]; then
    interpreter="$ruby/bin/ruby"
  fi
  for bindir in bin exe; do
    [ -d "$bindir" ] || continue
    for script in "$bindir"/*; do
    [ -f "$script" ] || continue
    name=${script##*/}
    cp "$script" "$out/libexec/$name"
    chmod +x "$out/libexec/$name"
    printf '#!/bin/sh\\nRUBYLIB=%s${RUBYLIB:+:$RUBYLIB}\\nexport RUBYLIB\\nif [ -n "%s" ]; then\\n  PATH=%s${PATH:+:$PATH}\\n  export PATH\\nfi\\nif [ -n "%s" ]; then\\n  LD_LIBRARY_PATH=%s${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\\n  export LD_LIBRARY_PATH\\nfi\\nexec "%s" "%s/libexec/%s" "$@"\\n' \\
        "$rubylib" "$rubypath" "$rubypath" "$ldlibpath" "$ldlibpath" \\
        "$interpreter" "$out" "$name" > "$out/bin/$name"
    chmod +x "$out/bin/$name"
    done
  done
fi''')

ruby_gem_build_system = BuildSystem(
  'ruby-gem-build-system',
  Phases.of(
    Phase('unpack', (Shell(RUBY_GEM_UNPACK_SCRIPT),)),
    Phase('install', (Shell(RUBY_GEM_INSTALL_SCRIPT),)),
  ),
)

font_build_system = BuildSystem(
  'font-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('install', (Shell(FONT_INSTALL_SCRIPT),)),
  ),
)

jar_build_system = BuildSystem(
  'jar-build-system',
  Phases.of(
    Phase('install', (Shell(JAR_INSTALL_SCRIPT),)),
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
PYTHON_BUILD_SCRIPT = Text(
  '''python=$(command -v python3 || command -v python)
if [ -z "$python" ]; then
  echo "python-build-system: no python interpreter found" >&2
  exit 1
fi
'''
  + PYTHON_BUILD_ENVIRONMENT_SCRIPT.value
  + '''
site="$out/lib/python$("$python" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')/site-packages"
mkdir -p "$site" "$out/bin"
# Source archives fetched from GitHub/GitLab tarballs carry no VCS metadata,
# so setuptools-scm (and hatch-vcs) cannot infer the package version from the
# checkout.  Pretend the Nix package version when nothing else set one.
if [ -n "${SODS_VERSION:-}" ]; then
  export SETUPTOOLS_SCM_PRETEND_VERSION="${SETUPTOOLS_SCM_PRETEND_VERSION:-$SODS_VERSION}"
fi
# Legacy setup.py scripts import ``distutils``, which the standard library
# dropped in Python 3.12.  setuptools ships the replacement, but its
# ``distutils-precedence.pth`` file only runs from a site directory while a
# SODS input is merely on PYTHONPATH, so run setup.py through a launcher that
# imports setuptools first and then executes it as ``__main__``.
SODS_SETUP_PY='import runpy
import sys

try:
  import setuptools  # noqa: F401
except ImportError:
  pass
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'
run_setup_py() {
  "$python" -c "$SODS_SETUP_PY" "$@"
}
# A project that ships setuptools as its in-tree build backend cannot run
# through pip until setuptools' own command entry points are installed; use
# its setup.py directly instead (this is how setuptools bootstraps itself).
use_pip=
if [ -f setup.py ] && [ -f setuptools/build_meta.py ] && grep -q 'backend-path' pyproject.toml 2>/dev/null; then
  use_pip=
elif "$python" -c 'import pip' >/dev/null 2>&1; then
  use_pip=1
fi
if [ -n "$use_pip" ]; then
  "$python" -m pip install --ignore-installed --no-deps --no-build-isolation --prefix="$out" .
else
  use_pep517=0
  if [ -f pyproject.toml ]; then
    if "$python" - <<'PEP517CHECK'
import os
import pathlib
import sys
import tomllib

try:
  data = tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))
except Exception:
  sys.exit(1)
build = data.get('build-system') or {}
backend = build.get('build-backend')
if not isinstance(backend, str) or not backend:
  sys.exit(1)
module = backend.split(':', 1)[0]
# setuptools bootstrapping itself ships its backend in tree and runs its
# setup.py directly; every other project builds through its real backend so
# tools such as setuptools can read the pyproject layout (src packages,
# entry points) instead of the synthetic setup.py fallback.
if pathlib.Path('setuptools/build_meta.py').exists():
  if module == 'setuptools' or module.startswith('setuptools.'):
    sys.exit(1)
for path in reversed(build.get('backend-path') or []):
  sys.path.insert(0, os.path.abspath(str(path)))
try:
  __import__(module)
except Exception:
  sys.exit(1)
sys.exit(0)
PEP517CHECK
    then
      use_pep517=1
    fi
  fi
  if [ "$use_pep517" = 1 ]; then
    "$python" - "$site" "$python" <<'PEP517BUILD'
import configparser
import importlib
import os
import pathlib
import shutil
import sys
import tomllib
import zipfile

site = pathlib.Path(sys.argv[1])
python = sys.argv[2]
out = pathlib.Path(os.environ['out'])
data = tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))
build = data.get('build-system') or {}
backend = build.get('build-backend')
for path in reversed(build.get('backend-path') or []):
  sys.path.insert(0, os.path.abspath(str(path)))
module_name, _, object_path = backend.partition(':')
module = importlib.import_module(module_name)
target = module
for part in object_path.split('.'):
  if part:
    target = getattr(target, part)
wheelhouse = pathlib.Path(os.environ.get('TMPDIR', '/tmp')) / 'wheelhouse'
wheelhouse.mkdir(parents=True, exist_ok=True)
wheel_name = target.build_wheel(str(wheelhouse))
dist = os.environ.get('dist')
sdist_name = target.build_sdist(str(wheelhouse)) if dist else None
site.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(wheelhouse / wheel_name) as wheel:
  wheel.extractall(site)
for data_dir in list(site.glob('*.data')):
  for item in data_dir.iterdir():
    destination_root = site
    if item.name == 'scripts':
      destination_root = out / 'bin'
    elif item.name == 'headers':
      destination_root = out / 'include'
    elif item.name == 'data':
      destination_root = out
    elif item.name in ('purelib', 'platlib'):
      destination_root = site
    else:
      continue
    destination_root.mkdir(parents=True, exist_ok=True)
    for entry in item.iterdir():
      destination = destination_root / entry.name
      if entry.is_dir():
        shutil.copytree(entry, destination, dirs_exist_ok=True)
      else:
        shutil.copy2(entry, destination)
        if item.name == 'scripts':
          destination.chmod(0o755)
  shutil.rmtree(data_dir)
for entry_file in site.glob('*.dist-info/entry_points.txt'):
  parser = configparser.ConfigParser()
  parser.optionxform = str
  parser.read(entry_file, encoding='utf-8')
  for section in ('console_scripts', 'gui_scripts'):
    if not parser.has_section(section):
      continue
    for script_name, target_spec in parser.items(section):
      module_path, _, attribute = target_spec.partition(':')
      script = out / 'bin' / script_name
      script.parent.mkdir(parents=True, exist_ok=True)
      lines = [
        f'#!{python}',
        'import importlib',
        'import sys',
        f'target = importlib.import_module({module_path!r})',
      ]
      for part in attribute.split('.'):
        if part:
          lines.append(f'target = getattr(target, {part!r})')
      lines += ['if __name__ == "__main__":', '  sys.exit(target())']
      script.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')
      script.chmod(0o755)
if dist:
  pathlib.Path(dist).mkdir(parents=True, exist_ok=True)
  for artifact in (wheel_name, sdist_name):
    shutil.copy2(wheelhouse / artifact, pathlib.Path(dist) / artifact)
PEP517BUILD
  else
    use_pyproject=0
  if [ -f pyproject.toml ]; then
    if [ ! -f setup.py ]; then
      use_pyproject=1
    elif ! "$python" - <<'PYCHECK'
from setuptools.config.pyprojecttoml import read_configuration

read_configuration('pyproject.toml', True)
PYCHECK
    then
      # A setup.py shim can still defer all metadata to pyproject.toml, which
      # older host setuptools releases cannot parse (for example PEP 639
      # ``license = "MIT"``).  Fall back to the generated setup.py below.
      use_pyproject=1
    fi
  fi
  if [ "$use_pyproject" = 1 ]; then
    "$python" - <<'PY'
import fnmatch
import os
import pathlib
import re
import tomllib

root = pathlib.Path('.')
data = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))
project = data.get('project', {})
if not isinstance(project, dict):
  project = {}
store_name = os.environ.get('SODS_PACKAGE', '')
name = project.get('name')
if not isinstance(name, str) or not name:
  name = store_name.rsplit('-', 1)[0] if store_name else 'package'
version = project.get('version')
dynamic = project.get('dynamic', [])
if not isinstance(dynamic, list):
  dynamic = []
if not isinstance(version, str) or not version or 'version' in dynamic:
  version = None
if version is None:
  version = os.environ.get('SODS_VERSION')
if version is None and store_name:
  prefix = f'{name}-'
  if store_name.startswith(prefix):
    version = store_name[len(prefix):]
  elif '-' in store_name:
    version = store_name.rsplit('-', 1)[-1]
if not version:
  version = '0'
# setuptools validates the version as PEP 440.  Nixpkgs uses versions such as
# ``2.0.0-unstable-2026-12-02`` that are not valid PEP 440, so map the
# remainder into a local version segment before generating setup.py.
try:
  from packaging.version import Version
except ImportError:
  Version = None
valid_version = False
if Version is not None:
  try:
    Version(version)
    valid_version = True
  except Exception:
    valid_version = False
if not valid_version:
  match = re.match(r'^(\\d+(?:\\.\\d+)*)(.*)$', version)
  if match:
    release, rest = match.groups()
    local = re.sub(r'[^A-Za-z0-9]+', '.', rest).strip('.').lower()
    version = f'{release}+{local}' if local else release
  else:
    local = re.sub(r'[^A-Za-z0-9]+', '.', version).strip('.').lower()
    version = local or '0'

tool_scm = data.get('tool', {}).get('setuptools_scm', {})
if isinstance(tool_scm, dict):
  write_to = tool_scm.get('write_to')
  if isinstance(write_to, str) and write_to:
    target = root / write_to
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f'version = {version!r}\\n', encoding='utf-8')

tool_setuptools = data.get('tool', {}).get('setuptools', {})
if not isinstance(tool_setuptools, dict):
  tool_setuptools = {}
packages_config = tool_setuptools.get('packages', {})
if not isinstance(packages_config, dict):
  packages_config = {}
find = packages_config.get('find', {})
if not isinstance(find, dict):
  find = {}
where = find.get('where', ['.'])
if isinstance(where, str):
  where = [where]
includes = find.get('include') or []
excludes = find.get('exclude') or []
packages = []
for base in where:
  if not isinstance(base, str):
    continue
  base_path = root / base
  if not base_path.is_dir():
    continue
  for path in sorted(base_path.rglob('__init__.py')):
    rel = path.parent.relative_to(base_path)
    if not rel.parts:
      continue
    package = '.'.join(rel.parts)
    if includes and not any(fnmatch.fnmatch(package, pattern) for pattern in includes):
      continue
    if any(fnmatch.fnmatch(package, pattern) for pattern in excludes):
      continue
    packages.append(package)
py_modules = tool_setuptools.get('py-modules') or tool_setuptools.get('py_modules') or []
if not isinstance(py_modules, list):
  py_modules = []
entry_points = {}
scripts = project.get('scripts', {})
if isinstance(scripts, dict) and scripts:
  entry_points['console_scripts'] = [f'{key} = {value}' for key, value in scripts.items()]
gui_scripts = project.get('gui-scripts', {})
if isinstance(gui_scripts, dict) and gui_scripts:
  entry_points['gui_scripts'] = [f'{key} = {value}' for key, value in gui_scripts.items()]
description = project.get('description', '')
if not isinstance(description, str):
  description = ''
(root / 'setup.py').write_text(
  'from setuptools import setup\\n\\n'
  'setup(\\n'
  f'    name={name!r},\\n'
  f'    version={version!r},\\n'
  f'    packages={packages!r},\\n'
  f'    py_modules={py_modules!r},\\n'
  f'    entry_points={entry_points!r},\\n'
  f'    description={description!r},\\n'
  ')\\n',
  encoding='utf-8',
)
(root / 'pyproject.toml').rename(root / 'pyproject.toml.sods-backup')
PY
  fi
  run_setup_py setup.py install --prefix="$out" --install-lib="$site" \\
    --install-scripts="$out/bin" --single-version-externally-managed \\
    --record=/dev/null
  fi
fi
if [ -n "${dist:-}" ]; then
  if [ -f setup.py ] && "$python" -c 'import setuptools' >/dev/null 2>&1; then
    mkdir -p "$dist"
    run_setup_py setup.py sdist --dist-dir="$dist"
  else
    # Some sdists ship a legacy setup.py shim that imports setuptools, while
    # the project builds with another backend (flit, hatchling) and does not
    # need setuptools.  Skip the source distribution instead of failing on a
    # missing import, but keep the declared output directory.
    mkdir -p "$dist"
  fi
fi'''
)

_PYTHON_PHASES = Phases.of(
  Phase('unpack', (Shell(UNPACK_SCRIPT),)),
  Phase('build', (Shell(PYTHON_BUILD_SCRIPT),)),
)

pyproject_build_system = BuildSystem('pyproject-build-system', _PYTHON_PHASES)

setuptools_build_system = BuildSystem('setuptools-build-system', _PYTHON_PHASES)

# Let CMake, pkg-config, the compiler, and the dynamic loader find libraries
# supplied by SODS inputs.
CMAKE_ENVIRONMENT_SCRIPT = Text(PYTHON_ENVIRONMENT_SCRIPT.value + '''
for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib/pkgconfig lib/x86_64-linux-gnu/pkgconfig share/pkgconfig; do
    if [ -d "$prefix/$directory" ]; then
      PKG_CONFIG_PATH=${PKG_CONFIG_PATH:+$PKG_CONFIG_PATH:}$prefix/$directory
    fi
  done
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      # Never put a C library input on the runtime loader path: host tools
      # such as /bin/sh start with the host dynamic loader, which cannot load
      # a foreign libc.so.6 (undefined symbol: __pointer_chk_guard,
      # version GLIBC_PRIVATE).  The compile-time search path keeps it.
      if [ ! -e "$prefix/$directory/libc.so.6" ]; then
        LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
      fi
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
  if [ -n "$flag" ]; then
    while :; do
      case "$flag" in
        *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
        *) break ;;
      esac
    done
    set -- "$@" "$flag"
  fi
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
    Phase(
      'build',
      (Shell(Text('cmake --build build --parallel "${SODS_JOBS:-1}"')),),
    ),
    Phase('install', (Shell(Text('cmake --install build')),)),
  ),
)

# Let pkg-config and the dynamic loader find libraries supplied by SODS
# inputs.  Meson discovers dependencies through pkg-config rather than the
# compiler's default search paths.
MESON_ENVIRONMENT_SCRIPT = Text(PYTHON_ENVIRONMENT_SCRIPT.value + '''
boost_include=
boost_library=
for entry in ${SODS_INPUTS:-}; do
  prefix=${entry#*=}
  for directory in lib/pkgconfig lib/x86_64-linux-gnu/pkgconfig share/pkgconfig; do
    if [ -d "$prefix/$directory" ]; then
      PKG_CONFIG_PATH=${PKG_CONFIG_PATH:+$PKG_CONFIG_PATH:}$prefix/$directory
    fi
  done
  for directory in lib lib64; do
    if [ -d "$prefix/$directory" ]; then
      # Never put a C library input on the runtime loader path: host tools
      # such as /bin/sh start with the host dynamic loader, which cannot load
      # a foreign libc.so.6 (undefined symbol: __pointer_chk_guard,
      # version GLIBC_PRIVATE).  The compile-time search path keeps it.
      if [ ! -e "$prefix/$directory/libc.so.6" ]; then
        LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$prefix/$directory
      fi
      LIBRARY_PATH=${LIBRARY_PATH:+$LIBRARY_PATH:}$prefix/$directory
    fi
  done
  if [ -d "$prefix/include" ]; then
    CPATH=${CPATH:+$CPATH:}$prefix/include
  fi
  # Meson's boost dependency ignores CPATH and LIBRARY_PATH; it only looks
  # at BOOST_INCLUDEDIR/BOOST_LIBRARYDIR, the machine file, or system paths.
  if [ -f "$prefix/include/boost/version.hpp" ]; then
    boost_include=$prefix/include
  fi
  if [ -d "$prefix/lib" ]; then
    for library in "$prefix"/lib/libboost_*; do
      if [ -e "$library" ]; then
        boost_library=$prefix/lib
        break
      fi
    done
  fi
done
if [ -n "$boost_include" ] && [ -n "$boost_library" ]; then
  BOOST_INCLUDEDIR=${BOOST_INCLUDEDIR:-$boost_include}
  BOOST_LIBRARYDIR=${BOOST_LIBRARYDIR:-$boost_library}
fi
export CPATH
export LIBRARY_PATH
export PKG_CONFIG_PATH
export LD_LIBRARY_PATH
export BOOST_INCLUDEDIR
export BOOST_LIBRARYDIR''')

MESON_CONFIGURE_SCRIPT = Text('''set --
while IFS= read -r flag; do
  if [ -n "$flag" ]; then
    while :; do
      case "$flag" in
        *@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;
        *) break ;;
      esac
    done
    set -- "$@" "$flag"
  fi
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
  'FONT_INSTALL_SCRIPT',
  'GNU_OUT_OF_TREE_BUILD_SCRIPT',
  'GNU_OUT_OF_TREE_CHECK_SCRIPT',
  'GNU_OUT_OF_TREE_CONFIGURE_SCRIPT',
  'GNU_OUT_OF_TREE_INSTALL_SCRIPT',
  'JAR_INSTALL_SCRIPT',
  'OPENSSL_BUILD_SCRIPT',
  'OPENSSL_CONFIGURE_SCRIPT',
  'OPENSSL_INSTALL_SCRIPT',
  'PERL_BUILD_SCRIPT',
  'PERL_CHECK_SCRIPT',
  'PERL_CONFIGURE_SCRIPT',
  'PERL_ENVIRONMENT_SCRIPT',
  'PERL_INSTALL_SCRIPT',
  'RUBY_GEM_INSTALL_SCRIPT',
  'RUBY_GEM_UNPACK_SCRIPT',
  'cargo_build_system',
  'cmake_build_system',
  'copy_build_system',
  'font_build_system',
  'gnu_build_system',
  'gnu_out_of_tree_build_system',
  'haskell_build_system',
  'jar_build_system',
  'meson_build_system',
  'openssl_build_system',
  'perl_build_system',
  'pyproject_build_system',
  'ruby_gem_build_system',
  'setuptools_build_system',
  'trivial_build_system',
]
