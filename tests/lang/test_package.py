from __future__ import annotations

from pathlib import Path

import pytest

from sods.core.hashing import sha256
from sods.pkgs.buildsystems import gnu_build_system
from sods.pkgs.errors import OriginError, PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package, call_package, package, package_scope


def source(name: str = 'source-1.0'):
  return origin(
    name,
    sha256(b'payload'),
    method='local',
    path=Path('/tmp/source'),
  )


def test_package_defaults_and_store_name() -> None:
  value = package(name='demo', version='1.2.3', source=source())
  assert value.store_name == 'demo-1.2.3'
  assert value.outputs == ('out',)
  assert value.impure_host_toolchain is False
  assert value.effective_phases is value.build_system.phases


def test_override_and_override_attrs() -> None:
  value = Package('demo', '1.0', source=source(), build_system=gnu_build_system)
  newer = value.override(version='2.0')
  assert newer.version == '2.0'
  assert value.version == '1.0'
  changed = value.override_attrs(lambda attrs: {**attrs, 'synopsis': 'changed'})
  assert changed.synopsis == 'changed'
  with pytest.raises(PackageError):
    value.override(unknown=True)


def test_package_hash_is_stable_and_ignores_dependency_graph() -> None:
  '''Hashing a package must not walk its inputs.

  Planning keeps packages in dicts and sets; structural hashing of the whole
  field set would recursively hash every dependency and turn deep dependency
  graphs exponential.  Name and version are consistent with structural
  equality, so hash collisions between variants fall back to ``==``.
  '''
  dependency = Package('dep', '2.0', source=source('dep-2.0'))
  value = Package('demo', '1.0', source=source())
  with_dependency = value.override(inputs=(dependency,))
  variant = value.override(synopsis='changed')
  assert hash(with_dependency) == hash(value)
  assert hash(variant) == hash(value)
  assert value == Package('demo', '1.0', source=source())
  assert variant not in {value}
  assert len({value, variant, with_dependency}) == 3


def test_call_package_injects_by_parameter_name() -> None:
  value = Package('demo', '1.0', source=source())

  def make(dependency: Package, enabled: bool = True) -> Package:
    assert enabled is True
    return dependency.override(synopsis='injected')

  result = call_package(make, {'dependency': value})
  assert result.synopsis == 'injected'

  def missing(unknown: Package) -> Package:
    return unknown

  with pytest.raises(PackageError):
    call_package(missing, {})


def test_package_scope() -> None:
  first = Package('first', '1.0', source=source('first-1.0'))
  second = Package('second', '1.0', source=source('second-1.0'))
  scope = package_scope(first, second, alias=first)
  assert scope['first'] is first
  assert scope['alias'] is first
  assert scope['second'] is second


def test_package_validation() -> None:
  with pytest.raises(PackageError):
    Package('bad/name', '1.0', source=source())
  with pytest.raises(PackageError):
    Package('demo', '1.0', source=source(), outputs=())
  with pytest.raises(PackageError):
    Package('demo', '1.0', source=source(), outputs=('out', 'out'))
  with pytest.raises(PackageError):
    Package('demo', '1.0', source=source(), outputs=('bad/name',))


def test_origin_validation() -> None:
  with pytest.raises(OriginError):
    origin('source', sha256(b'x'), method='unknown', url='https://example.invalid')
  with pytest.raises(OriginError):
    origin('source', sha256(b'x'), method='git-fetch', url='https://example.invalid')
  with pytest.raises(OriginError):
    origin('source', sha256(b'x'), method='local')
  with pytest.raises(OriginError):
    origin(
      'source',
      sha256(b'x'),
      method='url-fetch',
      url='https://example.invalid/source',
      submodules=True,
    )


def test_origin_accepts_a_base32_hash() -> None:
  value = origin(
    'source',
    '183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd',
    url='https://example.invalid/source',
  )
  assert value.sha256.base32() == '183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd'
