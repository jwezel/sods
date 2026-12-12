'''Declarative system values and a configuration store object.'''

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import record
from sods.pkgs.package import Package
from sods.profile.errors import ProfileError
from sods.profile.manifest import Manifest
from sods.store.store import Store

_HOSTNAME_RE = re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$')


@record
class Service:
  '''One Shepherd-style service description.'''

  name: str
  command: Text
  enabled: bool = True
  restart: bool = False
  requires: tuple[str, ...] = ()

  def to_dict(self) -> dict[str, object]:
    '''Return a JSON-compatible representation.'''
    return {
      'name': self.name,
      'command': self.command.value,
      'enabled': self.enabled,
      'restart': self.restart,
      'requires': list(self.requires),
    }


def ordered_services(services: tuple[Service, ...]) -> tuple[Service, ...]:
  '''Return services in dependency order, preserving declaration ties.'''
  remaining = list(services)
  ordered: list[Service] = []
  while remaining:
    ready = [
      service
      for service in remaining
      if all(
        dependency in {item.name for item in ordered} for dependency in service.requires
      )
    ]
    if not ready:
      raise ProfileError('service dependency cycle')
    for service in ready:
      ordered.append(service)
      remaining.remove(service)
  return tuple(ordered)


@record
class OperatingSystem:
  '''A declarative system configuration.'''

  hostname: str
  timezone: str = 'UTC'
  locale: str = 'C.UTF-8'
  packages: tuple[Package, ...] = ()
  services: tuple[Service, ...] = ()

  def __post_init__(self) -> None:
    if (
      not isinstance(self.hostname, str)
      or _HOSTNAME_RE.fullmatch(self.hostname) is None
    ):
      raise ProfileError(f'invalid hostname: {self.hostname!r}')
    if len({package.name for package in self.packages}) != len(self.packages):
      raise ProfileError('duplicate package names')
    if len({service.name for service in self.services}) != len(self.services):
      raise ProfileError('duplicate service names')
    names = {service.name for service in self.services}
    for service in self.services:
      missing = sorted(set(service.requires) - names)
      if missing:
        raise ProfileError(
          f'{service.name}: unknown service dependencies: {", ".join(missing)}'
        )
    ordered_services(self.services)

  def to_dict(self) -> dict[str, object]:
    '''Return the system description without package values.'''
    return {
      'hostname': self.hostname,
      'timezone': self.timezone,
      'locale': self.locale,
      'services': [service.to_dict() for service in self.services],
    }


def system_store_path(
  store: Store,
  operating_system: OperatingSystem,
  manifest: Manifest,
) -> StorePath:
  '''Materialise an OS configuration into a store object.

  This is a configuration tree, not a bootable image: it contains the hostname,
  timezone, locale, service descriptions, and the package manifest.
  '''
  manifest_versions = {entry.name: entry.version for entry in manifest.entries}
  missing = [
    f'{package.name}-{package.version}'
    for package in operating_system.packages
    if manifest_versions.get(package.name) != package.version
  ]
  if missing:
    raise ProfileError('system manifest does not match packages: ' + ', '.join(missing))
  temporary = Path(tempfile.mkdtemp(prefix='sods-system-'))
  root = temporary / 'system'
  etc = root / 'etc'
  try:
    (etc / 'sods').mkdir(parents=True)
    (etc / 'hostname').write_text(operating_system.hostname + '\n', encoding='utf-8')
    (etc / 'timezone').write_text(operating_system.timezone + '\n', encoding='utf-8')
    (etc / 'locale.conf').write_text(
      f'LANG={operating_system.locale}\n', encoding='utf-8'
    )
    (etc / 'os-release').write_text(
      'NAME="SODS"\n' 'ID=sods\n' 'PRETTY_NAME="SOftware Distribution System"\n',
      encoding='utf-8',
    )
    (etc / 'sods' / 'manifest.json').write_text(manifest.to_json(), encoding='utf-8')
    (etc / 'sods' / 'services.json').write_text(
      json.dumps(operating_system.to_dict(), indent=2, sort_keys=True) + '\n',
      encoding='utf-8',
    )
    service_lines = [
      f"{'1' if service.enabled else '0'}|{service.name}"
      f"|{'1' if service.restart else '0'}|{service.command.value}"
      for service in ordered_services(operating_system.services)
    ]
    (etc / 'sods' / 'services').write_text(
      '\n'.join(service_lines) + ('\n' if service_lines else ''),
      encoding='utf-8',
    )
    return store.add_path_to_store(
      f'system-{operating_system.hostname}', root, recursive=True
    )
  finally:
    shutil.rmtree(temporary, ignore_errors=True)


def root_system_path(
  state_dir: Path,
  operating_system: OperatingSystem,
  store_path: StorePath,
) -> Path:
  '''Point a stable GC root at ``store_path``.

  The link is replaced atomically, so a rebuild leaves one root for this
  hostname and the previous configuration becomes collectable.
  '''
  gcroots = Path(state_dir) / 'gcroots'
  try:
    gcroots.mkdir(parents=True, exist_ok=True)
    link = gcroots / f'system-{operating_system.hostname}'
    temporary = gcroots / f'.{link.name}.tmp-{uuid4().hex}'
    os.symlink(str(store_path), temporary)
    os.replace(temporary, link)
  except OSError as error:
    raise ProfileError(f'cannot root system configuration: {error}') from error
  return link
