'''Base packages rebuilt with stage-3 GCC and stage-4 glibc.

These are the same tested pure recipes as ``base.py``, but every package is
compiled by the stage-3 driver against a stage-4 sysroot.  The stage-4 glibc
is the first C library built by the self-hosted compiler.
'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.base import (
  bash_pure,
  coreutils_pure,
  gawk_pure,
  grep_pure,
  gzip_pure,
  openssl_pure,
  perl_pure,
  pkgconf_pure,
  python_pure,
  sed_pure,
  tar_pure,
  xz_pure,
  zstd_pure,
)
from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.buildsystems import trivial_build_system
from sods.pkgs.commencement import gnu_make
from sods.pkgs.modern import binutils_stage2, findutils_stage1, linux_headers
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell, Step
from sods.pkgs.stage3 import gcc_stage3, glibc_stage4

stage4_sysroot = Package(
  name='stage4-sysroot',
  version='0',
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    grep_pure,
    findutils_stage1,
    glibc_stage4,
    linux_headers,
  ),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41-stage4=//p')
headers=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^linux-headers-6.6.30=//p')
if [ -z "$glibc" ] || [ -z "$headers" ]; then exit 1; fi
mkdir -p "$out/usr/include" "$out/usr/lib" "$out/lib64"
cp -a "$glibc/include/." "$out/usr/include/"; chmod -R u+w "$out/usr/include"
cp -a "$headers/include/." "$out/usr/include/"; chmod -R u+w "$out/usr/include"
cp -a "$glibc/lib/." "$out/usr/lib/"; chmod -R u+w "$out/usr/lib"
for script in $(grep -Il "$glibc/lib" "$out"/usr/lib/*.so 2>/dev/null); do
  sed -i "s|$glibc/lib|/usr/lib|g" "$script"
done
ln -s ../usr/lib/ld-linux-x86-64.so.2 "$out/lib64/ld-linux-x86-64.so.2"'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('test -f "$out/usr/lib/libc.so.6"')),)),
  ),
)

cc_stage4 = Package(
  name='cc-stage4',
  version='12.5.0',
  builder=bash_pure,
  build_system=trivial_build_system,
  inputs=(
    bash_pure,
    coreutils_pure,
    sed_pure,
    gcc_stage3,
    stage4_sysroot,
    glibc_stage4,
  ),
  phases=Phases.of(
    Phase(
      'install',
      (
        Shell(
          Text(
            r'''gcc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^gcc-12.5.0-stage3=//p')
sysroot=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^stage4-sysroot-0=//p')
glibc=$(printf '%s\n' "$SODS_INPUTS" | sed -n 's/^glibc-2.41-stage4=//p')
bash_path=$(command -v bash)
mkdir -p "$out/bin"
cat > "$out/bin/cc" <<EOF
#!$bash_path
for arg in "\$@"; do
  case "\$arg" in
    -c|-S|-E|-M|-MM) exec "$gcc/bin/gcc" "\$@" --sysroot="$sysroot" ;;
  esac
done
exec "$gcc/bin/gcc" "\$@" --sysroot="$sysroot" -Wl,-rpath,"$glibc/lib" -Wl,-dynamic-linker,"$glibc/lib/ld-linux-x86-64.so.2"
EOF
chmod +x "$out/bin/cc"'''
          )
        ),
      ),
    ),
    Phase('check', (Shell(Text('"$out/bin/cc" --version | head -1')),)),
  ),
)

_BASE4_INPUTS = (
  bootstrap_binaries,
  binutils_stage2,
  cc_stage4,
  glibc_stage4,
  gnu_make,
  findutils_stage1,
)


def _rewrite_phases(phases: Phases, replacements: dict[str, str]) -> Phases:
  '''Return phases with input store names rewritten in shell steps.'''
  items: list[Phase] = []
  for phase in phases.items:
    steps: list[Step] = []
    for step in phase.steps:
      if isinstance(step, Shell):
        value = step.script.value
        for old, new in replacements.items():
          value = value.replace(old, new)
        steps.append(Shell(Text(value)))
      else:
        steps.append(step)
    items.append(Phase(phase.name, tuple(steps)))
  return Phases.of(*items)


coreutils_stage4 = coreutils_pure.override(version='9.1-stage4', inputs=_BASE4_INPUTS)
sed_stage4 = sed_pure.override(version='4.9-stage4', inputs=_BASE4_INPUTS)
grep_stage4 = grep_pure.override(version='3.11-stage4', inputs=_BASE4_INPUTS)
tar_stage4 = tar_pure.override(version='1.35-stage4', inputs=_BASE4_INPUTS)
bash_stage4 = bash_pure.override(version='5.2.37-stage4', inputs=_BASE4_INPUTS)
gawk_stage4 = gawk_pure.override(version='5.3.0-stage4', inputs=_BASE4_INPUTS)
gzip_stage4 = gzip_pure.override(version='1.14-stage4', inputs=_BASE4_INPUTS)
xz_stage4 = xz_pure.override(version='5.4.5-stage4', inputs=_BASE4_INPUTS)
zstd_stage4 = zstd_pure.override(version='1.5.7-stage4', inputs=_BASE4_INPUTS)
pkgconf_stage4 = pkgconf_pure.override(version='3.0.7-stage4', inputs=_BASE4_INPUTS)

_perl_stage4_phases = _rewrite_phases(
  perl_pure.effective_phases,
  {
    'modern-sysroot-0': 'stage4-sysroot-0',
    'gcc-12.5.0-stage2': 'gcc-12.5.0-stage3',
    'binutils-2.42': 'binutils-2.42-stage2',
    'glibc-2.41': 'glibc-2.41-stage4',
  },
).after(
  'sanitize-build-paths',
  Phase(
    'remove-stage3-sysroot',
    (
      Shell(Text(r'''store=${NIX_STORE:-${SODS_STORE:-}}
if [ -z "$store" ]; then echo "store directory is not set" >&2; exit 1; fi
for file in "$out"/lib/5.38.2/x86_64-linux-thread-multi/Config.pm \
            "$out"/lib/5.38.2/x86_64-linux-thread-multi/Config_heavy.pl; do
  [ -e "$file" ] || continue
  chmod u+w "$file"
  sed -i -E "s|$store/[a-z0-9]{32}-stage3-sysroot-0||g" "$file"
done''')),
    ),
  ),
)

perl_stage4 = perl_pure.override(
  version='5.38.2-stage4',
  inputs=_BASE4_INPUTS + (stage4_sysroot, gcc_stage3),
  phases=_perl_stage4_phases,
)

openssl_stage4 = openssl_pure.override(
  version='3.5.9-stage4',
  inputs=_BASE4_INPUTS + (perl_stage4,),
  phases=_rewrite_phases(
    openssl_pure.effective_phases,
    {'perl-5.38.2': 'perl-5.38.2-stage4'},
  ),
)

python_stage4 = python_pure.override(version='3.11.9-stage4', inputs=_BASE4_INPUTS)

__all__ = [
  'bash_stage4',
  'cc_stage4',
  'coreutils_stage4',
  'gawk_stage4',
  'grep_stage4',
  'gzip_stage4',
  'openssl_stage4',
  'perl_stage4',
  'pkgconf_stage4',
  'python_stage4',
  'sed_stage4',
  'stage4_sysroot',
  'tar_stage4',
  'xz_stage4',
  'zstd_stage4',
]
