from sods.core.text import Text
from sods.pkgs.base import (
  bash_pure,
  coreutils_pure,
  gawk_pure,
  grep_pure,
  gzip_pure,
  python_pure,
  sed_pure,
  tar_pure,
  xz_pure,
)
from sods.pkgs.buildsystems import UNPACK_SCRIPT, trivial_build_system
from sods.pkgs.commencement import gnu_make
from sods.pkgs.modern import (
  bison_stage1,
  binutils_stage2,
  findutils_stage1,
  gcc_stage2,
  glibc_stage2,
  linux_headers,
  m4_stage1,
)
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell
from sods.store.store import LocalStore

stage2_sysroot = Package(
  name='stage2-sysroot',
  version='0',
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    findutils_stage1,
    glibc_stage2,
    linux_headers,
    gcc_stage2,
  ),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41-stage2=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
mkdir -p "$out/usr/include" "$out/usr/lib" "$out/lib64"
cp -a "$glibc/include/." "$out/usr/include/"; chmod -R u+w "$out/usr/include"
cp -a "$headers/include/." "$out/usr/include/"; chmod -R u+w "$out/usr/include"
cp -a "$glibc/lib/." "$out/usr/lib/"; chmod -R u+w "$out/usr/lib"
for script in $(grep -Il "$glibc/lib" "$out"/usr/lib/*.so 2>/dev/null); do sed -i "s|$glibc/lib|/usr/lib|g" "$script"; done
ln -s ../usr/lib/ld-linux-x86-64.so.2 "$out/lib64/ld-linux-x86-64.so.2"'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('test -f "$out/usr/lib/libc.so.6"')),)),
  ),
)

cc_stage2 = Package(
  name='cc-stage2',
  version='12.5.0',
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    gcc_stage2,
    glibc_stage2,
    stage2_sysroot,
  ),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage2=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41-stage2=//p')
sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^stage2-sysroot-0=//p')
bash_path=$(command -v bash)
mkdir -p "$out/bin"
cat > "$out/bin/cc" <<EOF
#!$bash_path
for arg in "\$@"; do
  case "\$arg" in
    -c|-S|-E|-M|-MM|-shared|-r) exec "$gcc/bin/gcc" "\$@" ;;
  esac
done
exec "$gcc/bin/gcc" "\$@" -I"$sysroot/usr/include" -B"$sysroot/usr/lib" -L"$sysroot/usr/lib" -Wl,-rpath,"$glibc/lib" -Wl,-dynamic-linker,"$glibc/lib/ld-linux-x86-64.so.2"
EOF
chmod +x "$out/bin/cc"'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/cc" --version | head -1')),)),
  ),
)

glibc_stage3 = Package(
  name='glibc',
  version='2.41-stage3',
  source=glibc_stage2.source,
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    gawk_pure,
    gzip_pure,
    findutils_stage1,
    tar_pure,
    xz_pure,
    binutils_stage2,
    cc_stage2,
    stage2_sysroot,
    linux_headers,
    python_pure,
    m4_stage1,
    bison_stage1,
    gnu_make,
    glibc_stage2,
    gcc_stage2,
  ),
  phases=Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            r'''headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
export CPPFLAGS="-I$headers/include"
mkdir build
cd build
CC=cc ../configure --prefix="$out" --with-headers="$headers/include" --enable-kernel=4.19 --disable-werror --disable-profile --disable-nscd --without-selinux --build=x86_64-pc-linux-gnu --host=x86_64-pc-linux-gnu'''
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('make -j16')),)),
    Phase('install', (Shell(Text('make install')),)),
    Phase(
      'check',
      (
        Shell(
          Text(
            'test -e "$out/lib/libc.so.6" && "$out/lib/ld-linux-x86-64.so.2" --version | grep -q 2.41'
          )
        ),
      ),
    ),
  ),
)

__all__ = ['cc_stage2', 'glibc_stage3', 'stage2_sysroot']
