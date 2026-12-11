'''SQLite, converted from Guix.'''

from __future__ import annotations

from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package
from sods.pkgs.phases import Phase, Shell

_move_static_library = Shell(
  Text(
    'mkdir -p "$static/lib"\n'
    'mv "$out/lib/libsqlite3.a" "$static/lib/"\n'
    'if [ -f "$out/lib/libsqlite3.la" ]; then\n'
    '  sed -i "s/^old_library=.*/old_library=\'\'/" "$out/lib/libsqlite3.la"\n'
    'fi'
  )
)

_sqlite_phases = gnu_build_system.phases.skip('check').after(
  'install', Phase('move-static-library', (_move_static_library,))
)

_sqlite_flags = (
  Text(
    'CFLAGS=-O2 -g -DSQLITE_SECURE_DELETE -DSQLITE_ENABLE_FTS3 '
    '-DSQLITE_ENABLE_UNLOCK_NOTIFY -DSQLITE_ENABLE_COLUMN_METADATA'
  ),
)

sqlite = package(
  name='sqlite',
  version='3.39.3',
  source=origin(
    name='sqlite-autoconf-3390300.tar.gz',
    url='https://sqlite.org/2022/sqlite-autoconf-3390300.tar.gz',
    sha256='1f922kq16g7f4h3gpzim78lvrp5xw9nvlvqw97s2qgxyh8qgns3q',
  ),
  impure_host_toolchain=True,
  build_system=gnu_build_system,
  phases=_sqlite_phases,
  outputs=('out', 'static'),
  configure_flags=_sqlite_flags,
  # Guix's sqlite has no zlib input; keep the host's zlib.h out of the
  # configure check so the .la and .pc files do not grow a -lz.
  env=Map.of(ac_cv_header_zlib_h=Text('no')),
  synopsis='Embedded SQL database engine',
  description='A self-contained, serverless SQL database engine.',
  home_page='https://sqlite.org/',
  license='Public Domain',
)
