'''Bootstrap seed manifests for the Guix bootstrap tarballs.'''

from __future__ import annotations

import json
from pathlib import Path

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.guix import BootstrapSource
from sods.core.hashing import Hash, sha256
from sods.store.nar import dump_path
from sods.core.values import record


@record
class SeedEntry:
  '''One pinned source in a seed manifest.'''

  name: str
  version: str
  url: str
  sha256: Hash
  filename: str
  kind: str = 'tarball'

  def to_json(self) -> dict[str, str]:
    '''Return the deterministic JSON object for this entry.'''
    return {
      'name': self.name,
      'version': self.version,
      'url': self.url,
      'sha256': self.sha256.base32(),
      'filename': self.filename,
      'kind': self.kind,
    }

  @classmethod
  def from_json(cls, data: object) -> SeedEntry:
    '''Parse one manifest entry.'''
    if not isinstance(data, dict):
      raise BootstrapError('invalid seed entry')
    name = data.get('name')
    version = data.get('version', '')
    url = data.get('url')
    digest = data.get('sha256')
    filename = data.get('filename')
    kind = data.get('kind', 'tarball')
    if not (
      isinstance(name, str)
      and isinstance(version, str)
      and isinstance(url, str)
      and isinstance(digest, str)
      and isinstance(filename, str)
      and isinstance(kind, str)
    ):
      raise BootstrapError('seed entry is missing a string field')
    if not name or not url or not filename:
      raise BootstrapError('seed entry is missing name, url, or filename')
    if Path(filename).name != filename:
      raise BootstrapError(f'{name}: seed filename must be a plain name')
    try:
      hashed = Hash.from_base32(digest)
    except ValueError as error:
      raise BootstrapError(f'{name}: invalid sha256: {error}') from error
    if kind not in {'tarball', 'executable'}:
      raise BootstrapError(f'{name}: unsupported kind {kind!r}')
    return cls(name, version, url, hashed, filename, kind)


@record
class BootstrapSeed:
  '''A versioned list of bootstrap tarballs.'''

  version: int = 1
  entries: tuple[SeedEntry, ...] = ()

  def to_json(self) -> str:
    '''Return the deterministic seed manifest.'''
    payload = {
      'version': self.version,
      'entries': [entry.to_json() for entry in self.entries],
    }
    return json.dumps(payload, indent=2, sort_keys=True) + '\n'

  @classmethod
  def from_sources(cls, sources: tuple[BootstrapSource, ...]) -> BootstrapSeed:
    '''Build a seed manifest from pinned Guix sources.'''
    return cls(
      1,
      tuple(
        SeedEntry(
          source.name,
          source.version,
          source.urls()[0],
          source.hash(),
          source.filename,
          source.kind,
        )
        for source in sources
      ),
    )

  @classmethod
  def from_json(cls, text: str) -> BootstrapSeed:
    '''Parse a seed manifest.'''
    try:
      data = json.loads(text)
    except ValueError as error:
      raise BootstrapError(f'cannot parse seed manifest: {error}') from error
    if not isinstance(data, dict) or data.get('version') != 1:
      raise BootstrapError('unsupported seed manifest')
    entries = data.get('entries')
    if not isinstance(entries, list) or not entries:
      raise BootstrapError('seed manifest has no entries')
    parsed = tuple(SeedEntry.from_json(entry) for entry in entries)
    names = [entry.name for entry in parsed]
    if len(set(names)) != len(names):
      raise BootstrapError('seed manifest has duplicate names')
    return cls(1, parsed)

  def entry(self, name: str) -> SeedEntry:
    '''Return the entry called ``name``.'''
    for entry in self.entries:
      if entry.name == name:
        return entry
    raise BootstrapError(f'unknown seed entry: {name!r}')


def write_seed(directory: Path, seed: BootstrapSeed) -> Path:
  '''Write ``seed.json`` into ``directory`` and return its path.'''
  directory = Path(directory)
  directory.mkdir(parents=True, exist_ok=True)
  path = directory / 'seed.json'
  path.write_text(seed.to_json(), encoding='utf-8')
  return path


def load_seed(directory: Path) -> BootstrapSeed:
  '''Read ``seed.json`` from ``directory``.'''
  path = Path(directory) / 'seed.json'
  try:
    return BootstrapSeed.from_json(path.read_text(encoding='utf-8'))
  except OSError as error:
    raise BootstrapError(f'cannot read seed manifest: {error}') from error


def verify_seed(directory: Path) -> tuple[str, ...]:
  '''Verify every tarball in a seed directory and return their names.

  The seed directory must contain ``seed.json`` and each entry's tarball.
  '''
  directory = Path(directory)
  seed = load_seed(directory)
  names: list[str] = []
  for entry in seed.entries:
    path = directory / entry.filename
    try:
      data = path.read_bytes()
    except OSError as error:
      raise BootstrapError(f'{entry.name}: cannot read {path}: {error}') from error
    if entry.kind == 'executable':
      path.chmod(0o755)
      actual = sha256(dump_path(path))
    else:
      actual = sha256(data)
    if actual != entry.sha256:
      raise BootstrapError(
        f'{entry.name}: hash mismatch: got {actual.base32()}, '
        f'expected {entry.sha256.base32()}'
      )
    names.append(entry.name)
  return tuple(names)
