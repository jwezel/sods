'''Copy store paths between stores using NAR export/import.'''

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.store.store import PathInfo


class CopySource(Protocol):
  '''The source-side operations a copy needs.'''

  store_dir: str

  def is_valid_path(self, path: StorePath) -> bool: ...

  def query_path_info(self, path: StorePath) -> PathInfo | None: ...

  def export_nar(self, path: StorePath) -> bytes: ...


class CopyTarget(Protocol):
  '''The target-side operations a copy needs.'''

  store_dir: str

  def is_valid_path(self, path: StorePath) -> bool: ...

  def import_nar(
    self,
    path: StorePath,
    nar: bytes,
    references: Iterable[StorePath],
    *,
    deriver: StorePath | None = None,
  ) -> PathInfo: ...


def copy_paths(
  source: CopySource, target: CopyTarget, roots: Iterable[StorePath]
) -> tuple[StorePath, ...]:
  '''Copy each root and its references, dependencies first.

  The source and target must use the same store directory: store paths embed
  it, so a copy across different store directories is not a copy of the same
  objects.
  '''
  if source.store_dir != target.store_dir:
    raise SodsError(
      f'source store {source.store_dir!r} and target store '
      f'{target.store_dir!r} differ'
    )
  visiting: set[StorePath] = set()
  copied: list[StorePath] = []

  def visit(path: StorePath) -> None:
    if target.is_valid_path(path):
      return
    if path in visiting:
      raise SodsError(f'substitute cycle at {path}')
    info = source.query_path_info(path)
    if info is None:
      raise SodsError(f'path is not valid in the source: {path}')
    visiting.add(path)
    try:
      for reference in sorted(info.references, key=str):
        if reference != path:
          visit(reference)
      nar = source.export_nar(path)
      imported = target.import_nar(path, nar, info.references, deriver=info.deriver)
      if imported.nar_hash != info.nar_hash or imported.nar_size != info.nar_size:
        raise SodsError(f'{path}: imported NAR metadata differs')
      copied.append(path)
    finally:
      visiting.discard(path)

  for root in roots:
    visit(root)
  return tuple(copied)
