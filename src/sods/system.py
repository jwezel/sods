'''Declarative system values and a configuration store object.'''

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import record
from sods.profile.errors import ProfileError
from sods.pkgs.package import Package
from sods.profile.manifest import Manifest
from sods.store.store import Store


@record
class Service:
  '''One Shepherd-style service description.'''

  name: str
  command: Text
  enabled: bool = True

  def to_dict(self) -> dict[str, object]:
    '''Return a JSON-compatible representation.'''
    return {
      'name': self.name,
      'command': self.command.value,
      'enabled': self.enabled,
    }


@record
class OperatingSystem:
  '''A declarative system configuration.'''

  hostname: str
  timezone: str = 'UTC'
  locale: str = 'C.UTF-8'
  packages: tuple[Package, ...] = ()
  services: tuple[Service, ...] = ()

  def __post_init__(self) -> None:
    if not self.hostname or '/' in self.hostname or ' ' in self.hostname:
      raise ProfileError(f'invalid hostname: {self.hostname!r}')
    if len({service.name for service in self.services}) != len(self.services):
      raise ProfileError('duplicate service names')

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
    return store.add_path_to_store(
      f'system-{operating_system.hostname}', root, recursive=True
    )
  finally:
    shutil.rmtree(temporary, ignore_errors=True)
