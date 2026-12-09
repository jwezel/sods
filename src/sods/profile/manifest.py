'''Manifests: the declarative content of a profile.'''

from __future__ import annotations

import json

from sods.core.errors import InvalidStorePath
from sods.core.storepath import DEFAULT_STORE_DIR, StorePath, valid_name
from sods.core.values import Map, record
from sods.profile.errors import ProfileError


@record
class ManifestEntry:
  '''One package and its realised outputs.'''

  name: str
  version: str
  outputs: Map[str, str]

  def __post_init__(self) -> None:
    if not valid_name(self.name):
      raise ProfileError(f'invalid manifest package name: {self.name!r}')
    if not self.outputs:
      raise ProfileError(f'{self.name}: manifest entry has no outputs')
    for output, path in self.outputs.items():
      if not valid_name(output):
        raise ProfileError(f'{self.name}: invalid output name: {output!r}')
      if not path.startswith('/'):
        raise ProfileError(f'{self.name}: manifest output path is not absolute')

  def store_outputs(self, store_dir: str) -> Map[str, StorePath]:
    '''Return the output store paths for ``store_dir``.'''
    return Map(
      (output, StorePath.parse(path, store_dir))
      for output, path in self.outputs.items()
    )

  def to_dict(self) -> dict[str, object]:
    '''Return a JSON-compatible representation.'''
    return {
      'name': self.name,
      'version': self.version,
      'outputs': dict(self.outputs.items()),
    }

  @classmethod
  def from_dict(cls, data: dict[str, object]) -> ManifestEntry:
    '''Build an entry from JSON data.'''
    name = data.get('name')
    version = data.get('version')
    outputs = data.get('outputs')
    if not isinstance(name, str) or not isinstance(version, str):
      raise ProfileError('manifest entry needs name and version')
    if not isinstance(outputs, dict):
      raise ProfileError(f'{name}: manifest outputs must be an object')
    return cls(name, version, Map((str(k), str(v)) for k, v in outputs.items()))


@record
class Manifest:
  '''An ordered set of manifest entries, keyed by package name.'''

  entries: tuple[ManifestEntry, ...] = ()

  def __post_init__(self) -> None:
    names = [entry.name for entry in self.entries]
    if len(set(names)) != len(names):
      raise ProfileError('duplicate manifest package names')

  def get(self, name: str) -> ManifestEntry | None:
    '''Return the entry for ``name``.'''
    for entry in self.entries:
      if entry.name == name:
        return entry
    return None

  def add(self, entry: ManifestEntry) -> Manifest:
    '''Replace or append an entry.'''
    entries = tuple(
      existing for existing in self.entries if existing.name != entry.name
    )
    return Manifest((*entries, entry))

  def remove(self, name: str) -> Manifest:
    '''Remove an entry by name.'''
    return Manifest(tuple(entry for entry in self.entries if entry.name != name))

  def names(self) -> tuple[str, ...]:
    '''Return package names in manifest order.'''
    return tuple(entry.name for entry in self.entries)

  def to_json(self) -> str:
    '''Serialise the manifest deterministically.'''
    return (
      json.dumps(
        {
          'version': 1,
          'packages': [entry.to_dict() for entry in self.entries],
        },
        indent=2,
        sort_keys=True,
      )
      + '\n'
    )

  @classmethod
  def from_json(cls, text: str) -> Manifest:
    '''Parse a manifest, rejecting malformed data.'''
    try:
      data = json.loads(text)
    except json.JSONDecodeError as error:
      raise ProfileError(f'invalid manifest JSON: {error}') from error
    if not isinstance(data, dict) or data.get('version') != 1:
      raise ProfileError('unsupported manifest version')
    packages = data.get('packages')
    if not isinstance(packages, list):
      raise ProfileError('manifest packages must be a list')
    try:
      entries = tuple(ManifestEntry.from_dict(item) for item in packages)
    except (InvalidStorePath, TypeError, ValueError) as error:
      raise ProfileError(f'invalid manifest entry: {error}') from error
    return cls(entries)
