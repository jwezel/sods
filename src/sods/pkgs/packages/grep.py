'''GNU grep, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

# Guix applies grep-timing-sensitive-test.patch during unpack.  The hunk still
# applies to grep 3.11 with fuzz, so keep it inline and keep the package pure.
_patch_timing_test = Shell(Text('''cat > "$TMPDIR/grep-timing.patch" <<'PATCH'
Skip this performance regression test.

The test measures things on the order of 20ms.  On a loaded machine, we
have seen enough variation that the test would fail.

--- grep-2.22/tests/long-pattern-perf	2016-01-03 12:52:38.491575007 +0100
+++ grep-2.22/tests/long-pattern-perf	2016-01-03 12:53:39.768464687 +0100
@@ -16,6 +16,7 @@
 # You should have received a copy of the GNU General Public License
 # along with this program.  If not, see <http://www.gnu.org/licenses/>.
 
+exit 77
 . "${srcdir=.}/init.sh"; path_prepend_ ../src
 
 fail=0
PATCH
patch -p1 --batch < "$TMPDIR/grep-timing.patch"'''))

# Guix points egrep and fgrep at the absolute grep binary.
_fix_egrep_and_fgrep = Shell(
  Text('sed -i "s|^exec grep|exec $out/bin/grep|" ' '"$out/bin/egrep" "$out/bin/fgrep"')
)

grep = package(
  name='grep',
  version='3.11',
  source=origin(
    name='grep-3.11.tar.xz',
    url='https://mirrors.kernel.org/gnu/grep/grep-3.11.tar.xz',
    urls=('https://ftp.gnu.org/gnu/grep/grep-3.11.tar.xz',),
    sha256='1avf4x8skxbqrjp5j2qr9sp5vlf8jkw2i5bdn51fl3cxx3fsxchx',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.after(
    'unpack', Phase('patch-timing-sensitive-test', (_patch_timing_test,))
  ).after('install', Phase('fix-egrep-and-fgrep', (_fix_egrep_and_fgrep,))),
  configure_flags=(Text('--enable-perl-regexp'),),
  synopsis='Print lines matching a pattern',
  description='GNU grep searches text for lines matching a pattern.',
  home_page='https://www.gnu.org/software/grep/',
  license='GPL-3.0-or-later',
)
