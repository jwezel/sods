'''GNU Findutils, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

# Guix applies findutils-localstatedir.patch during unpack.  The install hook
# would otherwise try to create /var, which the build sandbox cannot write.
_localstatedir_patch = Shell(
  Text('''cat > "$TMPDIR/findutils-localstatedir.patch" <<'PATCH'
Do not try to create $localstatedir (aka. /var) since we don't have
write access.

--- findutils-4.4.2/locate/Makefile.in	2015-06-04 12:40:52.690935795 +0200
+++ findutils-4.4.2/locate/Makefile.in	2015-06-04 12:41:32.087286685 +0200
@@ -1212,7 +1212,7 @@ updatedb: updatedb.sh Makefile
 	chmod +x $@
 
 install-data-hook:
-	$(top_srcdir)/build-aux/mkinstalldirs $(DESTDIR)$(localstatedir)
+	true
 
 dblocation.texi: Makefile
 	echo '@set LOCATE_DB $(LOCATE_DB)' > $@
PATCH
patch -p1 --batch < "$TMPDIR/findutils-localstatedir.patch"''')
)

findutils = package(
  name='findutils',
  version='4.10.0',
  source=origin(
    name='findutils-4.10.0.tar.xz',
    url='https://mirrors.kernel.org/gnu/findutils/findutils-4.10.0.tar.xz',
    urls=('https://ftp.gnu.org/gnu/findutils/findutils-4.10.0.tar.xz',),
    sha256='1xd4y24qfsdfp3ndz7d5j49lkhbhpzgr13wrvsmx4izjgyvf11qk',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=gnu_build_system.phases.after(
    'unpack', Phase('apply-localstatedir-patch', (_localstatedir_patch,))
  ),
  configure_flags=(Text('--localstatedir=/var'),),
  synopsis='Operating on files matching given criteria',
  description='GNU Findutils provides find, locate, updatedb, and xargs.',
  home_page='https://www.gnu.org/software/findutils/',
  license='GPL-3.0-or-later',
)
