'''The package set.'''

from importlib import metadata

from sods.core.values import Map
from sods.pkgs.buildsystems import (
  BuildSystem,
  cargo_build_system,
  cmake_build_system,
  copy_build_system,
  gnu_build_system,
  haskell_build_system,
  meson_build_system,
  openssl_build_system,
  pyproject_build_system,
  setuptools_build_system,
  trivial_build_system,
)
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import Origin, origin
from sods.pkgs.package import Package, call_package, package, package_scope
from sods.pkgs.packages.gzip import gzip
from sods.pkgs.packages.bash import bash
from sods.pkgs.packages.bc import bc
from sods.pkgs.packages.bison import bison
from sods.pkgs.packages.bzip2 import bzip2
from sods.pkgs.packages.coreutils import coreutils
from sods.pkgs.packages.diffutils import diffutils
from sods.pkgs.packages.ed import ed
from sods.pkgs.packages.file import file
from sods.pkgs.packages.flex import flex
from sods.pkgs.packages.findutils import findutils
from sods.pkgs.packages.gawk import gawk
from sods.pkgs.packages.grep import grep
from sods.pkgs.packages.hello import hello
from sods.pkgs.packages.lzip import lzip
from sods.pkgs.packages.m4 import m4
from sods.pkgs.packages.make import make
from sods.pkgs.packages.ncurses import ncurses
from sods.pkgs.packages.patch import patch
from sods.pkgs.packages.python_attrs import python_attrs
from sods.pkgs.packages.readline import readline
from sods.pkgs.packages.sed import sed
from sods.pkgs.packages.sqlite import sqlite
from sods.pkgs.packages.tar import tar
from sods.pkgs.packages.which import which
from sods.pkgs.packages.xz import xz
from sods.pkgs.packages.zlib import zlib
from sods.pkgs.packages.zstd import zstd
from sods.pkgs.base4 import (
  bash_stage4,
  coreutils_stage4,
  gawk_stage4,
  grep_stage4,
  gzip_stage4,
  openssl_stage4,
  perl_stage4,
  pkgconf_stage4,
  python_stage4,
  sed_stage4,
  tar_stage4,
  xz_stage4,
  zstd_stage4,
)
from sods.pkgs.phases import Copy, Phase, Phases, Run, Shell, Step

STAGE4_PACKAGES: tuple[tuple[str, Package], ...] = (
  ('bash-stage4', bash_stage4),
  ('coreutils-stage4', coreutils_stage4),
  ('gawk-stage4', gawk_stage4),
  ('grep-stage4', grep_stage4),
  ('gzip-stage4', gzip_stage4),
  ('openssl-stage4', openssl_stage4),
  ('perl-stage4', perl_stage4),
  ('pkgconf-stage4', pkgconf_stage4),
  ('python-stage4', python_stage4),
  ('sed-stage4', sed_stage4),
  ('tar-stage4', tar_stage4),
  ('xz-stage4', xz_stage4),
  ('zstd-stage4', zstd_stage4),
)

BASE_SETS: Map[str, tuple[tuple[str, Package], ...]] = Map(
  [('stage4-base', STAGE4_PACKAGES)]
)

_CORE_PACKAGES: list[tuple[str, Package]] = [
  ('bash', bash),
  ('bc', bc),
  ('bison', bison),
  ('bzip2', bzip2),
  ('coreutils', coreutils),
  ('diffutils', diffutils),
  ('ed', ed),
  ('file', file),
  ('flex', flex),
  ('findutils', findutils),
  ('gawk', gawk),
  ('grep', grep),
  ('gzip', gzip),
  ('lzip', lzip),
  ('m4', m4),
  ('make', make),
  ('hello', hello),
  ('ncurses', ncurses),
  ('patch', patch),
  ('python-attrs', python_attrs),
  ('readline', readline),
  ('sed', sed),
  ('sqlite', sqlite),
  ('tar', tar),
  ('which', which),
  ('xz', xz),
  ('zlib', zlib),
  ('zstd', zstd),
]


def discover_package_sets() -> tuple[Map[str, Package], ...]:
  '''Load installed external package sets from ``sods.package_sets`` entry points.'''
  sets: list[Map[str, Package]] = []
  for entry in metadata.entry_points(group='sods.package_sets'):
    try:
      loaded = entry.load()
    except Exception as error:
      raise PackageError(
        f'cannot load external package set {entry.name!r}: {error}'
      ) from error
    if not isinstance(loaded, Map):
      raise PackageError(
        f'invalid external package set {entry.name!r}: expected Map[str, Package]'
      )
    for name in loaded:
      value = loaded[name]
      if (
        not isinstance(name, str)
        or not isinstance(value, Package)
        or value.name != name
      ):
        raise PackageError(
          f'invalid external package set {entry.name!r}: entry {name!r} is not a matching Package'
        )
    sets.append(loaded)
  return tuple(sets)


def build_package_map() -> Map[str, Package]:
  '''Build the package registry from core packages plus installed package sets.'''
  entries = list(_CORE_PACKAGES)
  names = {name for name, _ in entries}
  for package_set in discover_package_sets():
    for name in package_set:
      if name in names:
        raise PackageError(f'duplicate package name: {name}')
      entries.append((name, package_set[name]))
      names.add(name)
  return Map(entries)


PACKAGES: Map[str, Package] = build_package_map()

STAGE4_REGISTRY: Map[str, Package] = Map(STAGE4_PACKAGES)


def package_by_name(name: str) -> Package:
  '''Look up a package in the built-in set.'''
  found = PACKAGES.get(name)
  if found is None:
    found = STAGE4_REGISTRY.get(name)
  if found is None:
    raise PackageError(f'unknown package: {name}')
  return found


__all__ = [
  'BuildSystem',
  'Copy',
  'Origin',
  'BASE_SETS',
  'PACKAGES',
  'STAGE4_PACKAGES',
  'STAGE4_REGISTRY',
  'Package',
  'Phase',
  'Phases',
  'Run',
  'Shell',
  'Step',
  'build_package_map',
  'call_package',
  'bash',
  'bc',
  'bison',
  'bzip2',
  'cargo_build_system',
  'cmake_build_system',
  'copy_build_system',
  'coreutils',
  'diffutils',
  'discover_package_sets',
  'ed',
  'file',
  'findutils',
  'flex',
  'gnu_build_system',
  'gawk',
  'grep',
  'gzip',
  'haskell_build_system',
  'lzip',
  'm4',
  'make',
  'meson_build_system',
  'hello',
  'openssl_build_system',
  'origin',
  'package',
  'package_by_name',
  'package_scope',
  'ncurses',
  'patch',
  'pyproject_build_system',
  'readline',
  'setuptools_build_system',
  'python_attrs',
  'sed',
  'sqlite',
  'tar',
  'trivial_build_system',
  'which',
  'xz',
  'zlib',
  'zstd',
]
