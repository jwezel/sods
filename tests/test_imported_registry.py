from __future__ import annotations

from sods.pkgs import PACKAGES
from sods.pkgs.imported import IMPORTED_PACKAGES
from sods.pkgs.package import Package


def test_core_packages_remain_registered_with_imported_namespace() -> None:
  assert 'hello' in PACKAGES
  assert PACKAGES['hello'].name == 'hello'


def test_imported_packages_are_composed_into_the_package_map() -> None:
  for name in IMPORTED_PACKAGES:
    imported = IMPORTED_PACKAGES[name]
    assert isinstance(imported, Package)
    assert PACKAGES[name] is imported
