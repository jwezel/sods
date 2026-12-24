'''A locking Store proxy for concurrent daemon requests.'''

from __future__ import annotations

import threading
from collections.abc import Iterable
from pathlib import Path

from sods.core.hashing import Hash
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.store.store import GcResult, PathInfo, Store, VerifyIssue


class LockedStore:
  '''Serialise access to a store shared by daemon worker threads.

  The lock is held per operation, not for a whole build, so queries can run
  between the store calls of a build.  A build's sandbox execution holds no
  store lock.
  '''

  def __init__(self, store: Store) -> None:
    self._store = store
    self._lock = threading.RLock()
    self.store_dir = store.store_dir

  def is_valid_path(self, path: StorePath) -> bool:
    with self._lock:
      return self._store.is_valid_path(path)

  def query_path_info(self, path: StorePath) -> PathInfo | None:
    with self._lock:
      return self._store.query_path_info(path)

  def query_all_valid_paths(self) -> frozenset[StorePath]:
    with self._lock:
      return self._store.query_all_valid_paths()

  def add_text_to_store(
    self,
    name: str,
    text: str | bytes | Text,
    *,
    references: Iterable[StorePath] = (),
  ) -> StorePath:
    with self._lock:
      return self._store.add_text_to_store(name, text, references=references)

  def add_path_to_store(
    self,
    name: str,
    source: Path,
    *,
    recursive: bool = True,
    references: Iterable[StorePath] | None = None,
    content_hash: Hash | None = None,
  ) -> StorePath:
    with self._lock:
      return self._store.add_path_to_store(
        name,
        source,
        recursive=recursive,
        references=references,
        content_hash=content_hash,
      )

  def add_nar_to_store(
    self,
    name: str,
    nar: bytes,
    *,
    references: Iterable[StorePath] | None = None,
  ) -> StorePath:
    with self._lock:
      return self._store.add_nar_to_store(name, nar, references=references)

  def add_data_to_store(
    self, name: str, data: bytes, *, executable: bool = False
  ) -> StorePath:
    with self._lock:
      return self._store.add_data_to_store(name, data, executable=executable)

  def export_nar(self, path: StorePath) -> bytes:
    with self._lock:
      return self._store.export_nar(path)

  def import_nar(
    self,
    path: StorePath,
    nar: bytes,
    references: Iterable[StorePath],
    *,
    deriver: StorePath | None = None,
  ) -> PathInfo:
    with self._lock:
      return self._store.import_nar(path, nar, references, deriver=deriver)

  def register_path(
    self,
    path: StorePath,
    references: frozenset[StorePath],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> PathInfo:
    with self._lock:
      return self._store.register_path(
        path,
        references,
        deriver=deriver,
        ultimate=ultimate,
        allow_self_references=allow_self_references,
      )

  def register_paths(
    self,
    outputs: Iterable[tuple[StorePath, frozenset[StorePath]]],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> tuple[PathInfo, ...]:
    with self._lock:
      return self._store.register_paths(
        outputs,
        deriver=deriver,
        ultimate=ultimate,
        allow_self_references=allow_self_references,
      )

  def references(self, path: StorePath) -> frozenset[StorePath]:
    with self._lock:
      return self._store.references(path)

  def referrers(self, path: StorePath) -> frozenset[StorePath]:
    with self._lock:
      return self._store.referrers(path)

  def closure(self, paths: Iterable[StorePath]) -> frozenset[StorePath]:
    with self._lock:
      return self._store.closure(paths)

  def verify(self) -> tuple[VerifyIssue, ...]:
    with self._lock:
      return self._store.verify()

  def collect_garbage(
    self, roots: Iterable[StorePath], *, collect_all: bool = False
  ) -> GcResult:
    with self._lock:
      return self._store.collect_garbage(roots, collect_all=collect_all)

  def close(self) -> None:
    with self._lock:
      close = getattr(self._store, 'close', None)
      if close is not None:
        close()
