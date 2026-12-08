'''Build systems as values with default phases and flags.'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import record
from sods.pkgs.phases import Phases, Phase, Shell

UNPACK_SCRIPT = Text('''if [ "${SODS_SOURCE_KIND:-tarball}" = directory ]; then
  cp -a "$src/." .
  chmod -R u+w .
else
  tar xf "$src" --strip-components=1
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


def _gnu_phases() -> Phases:
  return Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase('configure', (Shell(CONFIGURE_SCRIPT),)),
    Phase('build', (Shell(BUILD_SCRIPT),)),
    Phase('check', (Shell(Text('make check')),)),
    Phase('install', (Shell(INSTALL_SCRIPT),)),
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

pyproject_build_system = BuildSystem(
  'pyproject-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'build',
      (
        Shell(
          Text(
            'python3 -m pip install --no-deps --no-build-isolation ' '--prefix="$out" .'
          )
        ),
      ),
    ),
  ),
)

cmake_build_system = BuildSystem(
  'cmake-build-system',
  Phases.of(
    Phase('unpack', (Shell(UNPACK_SCRIPT),)),
    Phase(
      'configure',
      (
        Shell(
          Text(
            'cmake -S . -B build '
            '-DCMAKE_INSTALL_PREFIX="$out" '
            '-DCMAKE_BUILD_TYPE=Release'
          )
        ),
      ),
    ),
    Phase('build', (Shell(Text('cmake --build build')),)),
    Phase('install', (Shell(Text('cmake --install build')),)),
  ),
)

__all__ = [
  'BuildSystem',
  'cmake_build_system',
  'copy_build_system',
  'gnu_build_system',
  'pyproject_build_system',
  'trivial_build_system',
]
