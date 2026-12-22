from __future__ import annotations

import pytest

from sods.core.values import Map
from sods.pkgs import PACKAGES, build_package_map
from sods.pkgs.errors import PackageError
from sods.pkgs.package import Package


class _Entry:
  def __init__(self, name: str, value: object) -> None:
    self.name = name
    self._value = value

  def load(self) -> object:
    return self._value


def test_core_packages_are_registered_without_plugins() -> None:
  assert 'hello' in PACKAGES
  assert PACKAGES['hello'].name == 'hello'


def test_external_package_set_is_merged(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  demo = Package(name='demo', version='1.0')
  entry = _Entry('nix', Map([('demo', demo)]))

  def fake_entry_points(*, group: str) -> list[_Entry]:
    return [entry] if group == 'sods.package_sets' else []

  monkeypatch.setattr('sods.pkgs.metadata.entry_points', fake_entry_points)
  packages = build_package_map()
  assert packages['demo'] is demo
  assert 'hello' in packages


def test_duplicate_external_package_name_is_rejected(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  entry = _Entry('nix', Map([('hello', Package(name='hello', version='1.0'))]))

  def fake_entry_points(*, group: str) -> list[_Entry]:
    return [entry] if group == 'sods.package_sets' else []

  monkeypatch.setattr('sods.pkgs.metadata.entry_points', fake_entry_points)
  with pytest.raises(PackageError, match='duplicate package name'):
    build_package_map()


def test_malformed_external_package_set_is_rejected(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  entry = _Entry('bad', Map([('demo', 'not-a-package')]))

  def fake_entry_points(*, group: str) -> list[_Entry]:
    return [entry] if group == 'sods.package_sets' else []

  monkeypatch.setattr('sods.pkgs.metadata.entry_points', fake_entry_points)
  with pytest.raises(PackageError, match='invalid external package set'):
    build_package_map()
