'''Profiles: generations of a manifest with a symlink farm.'''

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Iterable
from pathlib import Path
from uuid import uuid4

from sods.core.storepath import DEFAULT_STORE_DIR, StorePath, valid_name
from sods.profile.errors import ProfileError
from sods.profile.manifest import Manifest
from sods.store.layout import default_state_dir
from sods.store.store import Store

MANIFEST_NAME = 'manifest.json'

_MERGE_DIRECTORIES = frozenset(
  {'bin', 'sbin', 'share', 'lib', 'lib64', 'include', 'etc', 'libexec'}
)


class ProfileManager:
  '''Manage generations of one profile.'''

  def __init__(
    self,
    name: str = 'default',
    *,
    state_dir: Path | None = None,
    store_dir: str = DEFAULT_STORE_DIR,
  ) -> None:
    if not valid_name(name):
      raise ProfileError(f'invalid profile name: {name!r}')
    self.name = name
    self.store_dir = store_dir
    self.state_dir = Path(state_dir) if state_dir is not None else default_state_dir()
    self.profiles_dir = self.state_dir / 'profiles'
    self.profiles_dir.mkdir(parents=True, exist_ok=True)
    self.profile_path = self.profiles_dir / name

  def generation_links(self) -> tuple[Path, ...]:
    '''Return generation links in numeric order.'''
    prefix = f'{self.name}-'
    suffix = '-link'
    found: list[tuple[int, Path]] = []
    for link in self.profiles_dir.iterdir():
      if not link.name.startswith(prefix) or not link.name.endswith(suffix):
        continue
      middle = link.name[len(prefix) : -len(suffix)]
      try:
        number = int(middle)
      except ValueError:
        continue
      found.append((number, link))
    return tuple(link for _, link in sorted(found))

  def generations(self) -> tuple[tuple[int, Path, StorePath], ...]:
    '''Return ``(number, link, store_path)`` for every generation.'''
    result: list[tuple[int, Path, StorePath]] = []
    for link in self.generation_links():
      number = int(link.name[len(self.name) + 1 : -len('-link')])
      try:
        target = os.readlink(link)
      except OSError as error:
        raise ProfileError(f'cannot read generation link {link}: {error}') from error
      result.append((number, link, self._parse_target(link, target)))
    return tuple(result)

  def _parse_target(self, link: Path, target: str) -> StorePath:
    '''Parse a generation target, inferring the store from an absolute path.

    Generation links store absolute paths.  Inferring the store directory from
    the target lets ``list-generations`` and ``roll-back`` work without opening
    the store or contacting a daemon.
    '''
    store_dir = str(Path(target).parent) if target.startswith('/') else self.store_dir
    try:
      return StorePath.parse(target, store_dir)
    except (OSError, ValueError) as error:
      raise ProfileError(f'{link} points at {target!r}: {error}') from error

  def current(self) -> tuple[int, Path, StorePath] | None:
    '''Return the current generation, if one exists.'''
    if not self.profile_path.is_symlink():
      return None
    try:
      target = os.readlink(self.profile_path)
    except OSError as error:
      raise ProfileError(
        f'cannot read profile link {self.profile_path}: {error}'
      ) from error
    if target.startswith('/'):
      store_path = self._parse_target(self.profile_path, target)
      for number, link, path in self.generations():
        if path == store_path:
          return (number, link, path)
      return None
    link = self.profiles_dir / target
    for number, existing, path in self.generations():
      if existing == link:
        return (number, existing, path)
    return None

  def current_manifest(self) -> Manifest:
    '''Read the manifest of the current generation.'''
    current = self.current()
    if current is None:
      return Manifest()
    manifest_path = Path(current[2].path) / MANIFEST_NAME
    try:
      return Manifest.from_json(manifest_path.read_text(encoding='utf-8'))
    except OSError as error:
      raise ProfileError(f'cannot read profile manifest: {error}') from error

  def switch(self, generation: tuple[int, Path, StorePath]) -> None:
    '''Atomically point the profile at ``generation``.'''
    _, link, _ = generation
    temporary = self.profiles_dir / f'.{self.name}.tmp-{uuid4().hex}'
    try:
      os.symlink(link.name, temporary)
      os.replace(temporary, self.profile_path)
    except OSError as error:
      if temporary.exists() or temporary.is_symlink():
        temporary.unlink()
      raise ProfileError(f'cannot switch profile: {error}') from error

  def add_generation(self, store_path: StorePath) -> tuple[int, Path, StorePath]:
    '''Add a generation link and switch to it.'''
    existing = self.generations()
    for _, link, path in existing:
      if path.store_dir != store_path.store_dir:
        raise ProfileError(
          f'profile {self.name!r} generation {link.name} uses store '
          f'{path.store_dir}, not {store_path.store_dir}'
        )
    number = max((item[0] for item in existing), default=0) + 1
    link = self.profiles_dir / f'{self.name}-{number}-link'
    os.symlink(str(store_path), link)
    generation = (number, link, store_path)
    self.switch(generation)
    return generation

  def rollback(self) -> tuple[int, Path, StorePath]:
    '''Switch to the previous generation.'''
    current = self.current()
    if current is None:
      raise ProfileError(f'profile {self.name!r} has no current generation')
    generations = self.generations()
    numbers = [number for number, _, _ in generations]
    index = numbers.index(current[0])
    if index == 0:
      raise ProfileError(f'profile {self.name!r} has no previous generation')
    previous = generations[index - 1]
    self.switch(previous)
    return previous

  def delete_generations(
    self, numbers: Iterable[int]
  ) -> tuple[tuple[int, Path, StorePath], ...]:
    '''Delete generation links, refusing to delete the current generation.'''
    requested = set(numbers)
    generations = self.generations()
    existing = {number for number, _, _ in generations}
    missing = requested - existing
    if missing:
      raise ProfileError(f'no such generation(s): {sorted(missing)}')
    current = self.current()
    if current is not None and current[0] in requested:
      raise ProfileError(f'cannot delete the current generation {current[0]}')
    deleted: list[tuple[int, Path, StorePath]] = []
    for number, link, path in generations:
      if number not in requested:
        continue
      try:
        link.unlink()
      except OSError as error:
        raise ProfileError(f'cannot delete generation link {link}: {error}') from error
      deleted.append((number, link, path))
    return tuple(deleted)

  def roots(self) -> frozenset[StorePath]:
    '''Return the store paths of every generation.'''
    return frozenset(path for _, _, path in self.generations())

  def remove_all_generations(self) -> None:
    '''Delete every generation link and the profile symlink.'''
    for _, link, _ in self.generations():
      try:
        link.unlink()
      except OSError as error:
        raise ProfileError(f'cannot remove generation link: {error}') from error
    if self.profile_path.is_symlink():
      self.profile_path.unlink()

  def gc_roots(self) -> frozenset[StorePath]:
    '''Return profile generations plus explicit GC roots and result links.'''
    roots: set[StorePath] = set(self.roots())
    for link in (self.state_dir / 'gcroots').glob('*'):
      try:
        target = os.readlink(link)
        roots.add(StorePath.parse(target, self.store_dir))
      except (OSError, ValueError):
        continue
    result = Path.cwd() / 'result'
    if result.is_symlink():
      try:
        roots.add(StorePath.parse(os.readlink(result), self.store_dir))
      except (OSError, ValueError):
        pass
    return frozenset(roots)


def _merge_child(destination: Path, child: Path) -> None:
  '''Merge one file or directory into a profile tree, first package wins.'''
  if child.name == MANIFEST_NAME:
    return
  target = destination / child.name
  if child.is_dir() and not child.is_symlink():
    if target.is_symlink():
      return
    if target.exists() and not target.is_dir():
      raise ProfileError(f'profile collision: {target} is not a directory')
    _merge_tree(target, child)
  elif not target.exists() and not target.is_symlink():
    target.symlink_to(child)


def _merge_tree(destination: Path, source: Path) -> None:
  if source.is_symlink() or not source.is_dir():
    return
  try:
    destination.mkdir(parents=True, exist_ok=True)
  except OSError as error:
    raise ProfileError(
      f'profile collision: cannot create {destination}: {error}'
    ) from error
  for child in sorted(source.iterdir(), key=lambda item: item.name):
    _merge_child(destination, child)


def create_generation(
  manager: ProfileManager,
  store: Store,
  manifest: Manifest,
) -> tuple[int, Path, StorePath]:
  '''Materialise a manifest into a profile store object and switch to it.'''
  temporary = Path(tempfile.mkdtemp(prefix='sods-profile-'))
  profile_dir = temporary / 'profile'
  profile_dir.mkdir()
  try:
    (profile_dir / MANIFEST_NAME).write_text(manifest.to_json(), encoding='utf-8')
    for entry in manifest.entries:
      for output_path in entry.store_outputs(store.store_dir).values():
        source = Path(output_path.path)
        if not source.exists() and not source.is_symlink():
          raise ProfileError(f'{entry.name}: output is missing: {source}')
        if source.is_dir() and not source.is_symlink():
          for child in sorted(source.iterdir(), key=lambda item: item.name):
            _merge_child(profile_dir, child)
        else:
          target = profile_dir / source.name
          if not target.exists() and not target.is_symlink():
            target.symlink_to(source)
    store_path = store.add_path_to_store(
      f'profile-{manager.name}', profile_dir, recursive=True
    )
  finally:
    shutil.rmtree(temporary, ignore_errors=True)
  return manager.add_generation(store_path)
