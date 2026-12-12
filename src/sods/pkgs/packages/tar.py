'''GNU tar, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.packages.zstd import zstd
from sods.pkgs.phases import Phase, Shell

# Guix applies both patches during unpack.  Keep them inline so the package
# module stays pure and the exact diffs are reviewable.
_skip_unreliable_tests = Shell(Text('''cat > "$TMPDIR/tar-skip.patch" <<'TAR_PATCH_1'
Skip tests that rely on unlinkat(2) behavior that varies between
kernel versions and is unspecified.

See <http://bugs.gnu.org/20597>
and <http://lists.gnu.org/archive/html/bug-tar/2015-06/msg00000.html>.

--- tar-1.28/tests/testsuite	2014-07-27 22:35:27.000000000 +0200
+++ tar-1.28/tests/testsuite	2015-06-16 00:21:16.906380739 +0200
@@ -34680,6 +34680,7 @@ find .
 )"
 at_fn_check_prepare_notrace 'an embedded newline' "remfiles08a.at:31"
 ( $at_check_trace;
+exit 77
 mkdir gnu
 (cd gnu
 TEST_TAR_FORMAT=gnu
@@ -34762,6 +34763,7 @@ find .
 )"
 at_fn_check_prepare_notrace 'an embedded newline' "remfiles08b.at:36"
 ( $at_check_trace;
+exit 77
 mkdir gnu
 (cd gnu
 TEST_TAR_FORMAT=gnu
@@ -34850,6 +34852,7 @@ find .
 )"
 at_fn_check_prepare_notrace 'a `...` command substitution' "remfiles08c.at:31"
 ( $at_check_trace;
+exit 77
 mkdir gnu
 (cd gnu
 TEST_TAR_FORMAT=gnu
TAR_PATCH_1
patch -p1 --batch < "$TMPDIR/tar-skip.patch"
'''))

_remove_wholesparse_check = Shell(
  Text('''cat > "$TMPDIR/tar-sparse.patch" <<'TAR_PATCH_2'
This patch is needed in order to build Guix on a Btrfs file system.


From da922703282b0d3b8837a99a9c7fdd32f1d20d49 Mon Sep 17 00:00:00 2001
From: Mark H Weaver <mhw@netris.org>
Date: Tue, 9 Jan 2018 20:16:14 -0500
Subject: [PATCH] Remove nonportable check for files containing only zeroes.

This check benefitted only one unlikely case (large files containing
only zeroes, on systems that do not support SEEK_HOLE) and was based
on an assumption about file system behavior that is not mandated by
POSIX and no longer holds in practice, namely that for sufficiently
large files, (st_blocks == 0) implies that the file contains only
zeroes.  Examples of file systems that violate this assumption include
Linux's /proc file system and Btrfs.

* src/sparse.c (sparse_scan_file_wholesparse): Remove this function.
(sparse_scan_file_seek): Remove the initial check for files containing
only zeroes.
---
 src/sparse.c | 24 ------------------------
 1 file changed, 24 deletions(-)

diff --git a/src/sparse.c b/src/sparse.c
index d41c0ea..3de6560 100644
--- a/src/sparse.c
+++ b/src/sparse.c
@@ -261,26 +261,6 @@ sparse_scan_file_raw (struct tar_sparse_file *file)
   return tar_sparse_scan (file, scan_end, NULL);
 }
 
-static bool
-sparse_scan_file_wholesparse (struct tar_sparse_file *file)
-{
-  struct tar_stat_info *st = file->stat_info;
-  struct sp_array sp = {0, 0};
-
-  /* Note that this function is called only for truly sparse files of size >= 1
-     block size (checked via ST_IS_SPARSE before).  See the thread
-     http://www.mail-archive.com/bug-tar@gnu.org/msg04209.html for more info */
-  if (ST_NBLOCKS (st->stat) == 0)
-    {
-      st->archive_file_size = 0;
-      sp.offset = st->stat.st_size;
-      sparse_add_map (st, &sp);
-      return true;
-    }
-
-  return false;
-}
-
 #ifdef SEEK_HOLE
 /* Try to engage SEEK_HOLE/SEEK_DATA feature. */
 static bool
@@ -343,10 +323,6 @@ sparse_scan_file_seek (struct tar_sparse_file *file)
 static bool
 sparse_scan_file (struct tar_sparse_file *file)
 {
-  /* always check for completely sparse files */
-  if (sparse_scan_file_wholesparse (file))
-    return true;
-
   switch (hole_detection)
     {
     case HOLE_DETECTION_DEFAULT:
-- 
2.15.1

TAR_PATCH_2
patch -p1 --batch < "$TMPDIR/tar-sparse.patch"
''')
)

# Guix points tar's default shell at Bash instead of /bin/sh.
_set_shell_file_name = Shell(Text('sed -i "s|/bin/sh|/bin/bash|g" src/system.c'))

tar = package(
  name='tar',
  version='1.35',
  source=origin(
    name='tar-1.35.tar.xz',
    url='https://mirrors.kernel.org/gnu/tar/tar-1.35.tar.xz',
    urls=('https://ftp.gnu.org/gnu/tar/tar-1.35.tar.xz',),
    sha256='05nw7q7sazkana11hnf3f77lmybw1j9j6lsk93bsxirf6hvzyqjd',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  native_inputs=(zstd,),
  phases=gnu_build_system.phases.after(
    'unpack',
    Phase(
      'apply-tar-patches',
      (_skip_unreliable_tests, _remove_wholesparse_check),
    ),
  ).before('build', Phase('set-shell-file-name', (_set_shell_file_name,))),
  # The host's sys/acl.h declares different acl_*_at signatures; turn ACL
  # support off rather than patch tar's fallback declarations.
  configure_flags=(Text('--disable-acl'),),
  synopsis='Managing tar archives',
  description='GNU tar creates, lists, and extracts tar archives.',
  home_page='https://www.gnu.org/software/tar/',
  license='GPL-3.0-or-later',
)
