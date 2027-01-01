'''Package records and the Nix-style variation idioms.'''

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterable, Mapping
from dataclasses import fields
from typing import Any

from sods.core.storepath import valid_name
from sods.core.text import Text
from sods.core.values import Map, record
from sods.pkgs.buildsystems import BuildSystem, trivial_build_system
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import Origin
from sods.pkgs.phases import Phases


@record
class Package:
  '''A pure package description.

  Inputs are package values, not derivations.  Turning a package into a
  derivation is an effectful planning step in ``sods.lang.plan``.
  '''

  name: str
  version: str = '0'
  source: Origin | None = None
  sources: tuple[Origin, ...] = ()
  fixed_origin: Origin | None = None
  needs_source_dir: bool = True
  build_system: BuildSystem = trivial_build_system
  builder: Package | None = None
  phases: Phases | None = None
  configure_flags: tuple[Text, ...] = ()
  make_flags: tuple[Text, ...] = ()
  install_flags: tuple[Text, ...] = ()
  inputs: tuple[Package, ...] = ()
  native_inputs: tuple[Package, ...] = ()
  outputs: tuple[str, ...] = ('out',)
  source_root: str = ''
  env: Map[str, Text] = Map()
  synopsis: str = ''
  description: str = ''
  home_page: str = ''
  license: str = ''
  license_free: bool | None = None
  impure_host_toolchain: bool = False

  def __post_init__(self) -> None:
    if not valid_name(self.store_name):
      raise PackageError(f'invalid package name/version: {self.store_name!r}')
    if not self.outputs:
      raise PackageError('a package needs at least one output')
    if self.fixed_origin is not None and (self.source is not None or self.sources):
      raise PackageError('fixed packages cannot have sources')
    for output in self.outputs:
      if not valid_name(output):
        raise PackageError(f'invalid output name: {output!r}')
    if len(set(self.outputs)) != len(self.outputs):
      raise PackageError('duplicate output names')

  @property
  def store_name(self) -> str:
    '''Return the store-path name, ``name-version``.'''
    return f'{self.name}-{self.version}'

  def __hash__(self) -> int:
    '''Hash package identity without walking the dependency graph.

    Package equality is structural, so hashing the dataclass fields would
    recursively hash every input and make planning deep dependency graphs
    exponential.  Name and version are consistent with equality and avoid
    that traversal; collisions between same-version variants are resolved by
    structural equality.
    '''
    return hash((self.name, self.version))

  @property
  def effective_phases(self) -> Phases:
    '''Return the package's phase override or the build system default.'''
    return self.build_system.phases_for(self.phases)

  def override(self, **changes: object) -> Package:
    '''Return a copy with selected fields replaced.'''
    values = {field.name: getattr(self, field.name) for field in fields(self)}
    unknown = set(changes) - set(values)
    if unknown:
      raise PackageError(f'unknown package fields: {sorted(unknown)!r}')
    values.update(changes)
    return Package(**values)  # type: ignore[arg-type]

  def override_attrs(
    self, transform: Callable[[dict[str, object]], dict[str, object]]
  ) -> Package:
    '''Transform the complete field mapping and return a new package.'''
    values = {field.name: getattr(self, field.name) for field in fields(self)}
    return Package(**transform(values))  # type: ignore[arg-type]


def package(**fields: Any) -> Package:
  '''Build a package from keyword fields.'''
  return Package(**fields)


def call_package(
  function: Callable[..., Package], scope: Mapping[str, Package]
) -> Package:
  '''Call ``function`` with packages from ``scope`` matched by parameter name.

  Missing parameters without defaults are an error.  This is the Python
  analogue of Nix's ``callPackage`` and Guix's package/inherit injection.
  '''
  signature = inspect.signature(function)
  arguments: dict[str, Package] = {}
  for name, parameter in signature.parameters.items():
    if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
      continue
    if name in scope:
      arguments[name] = scope[name]
    elif parameter.default is inspect.Parameter.empty:
      raise PackageError(f'no package in scope for parameter {name!r}')
  return function(**arguments)


def package_scope(*packages: Package, **named: Package) -> Map[str, Package]:
  '''Build a name→package scope, rejecting duplicates.'''
  entries: list[tuple[str, Package]] = []
  for value in packages:
    entries.append((value.name, value))
  entries.extend(named.items())
  return Map(entries)
