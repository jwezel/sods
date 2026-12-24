'''The local store: registration, references, closure, verification, GC.'''

from __future__ import annotations

import os
import sqlite3
import stat
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from sods.core.hashing import Hash, HashAlgorithm, sha256
from sods.core.storepath import (
  DEFAULT_STORE_DIR,
  StorePath,
  fixed_output_path,
  source_path,
  text_path,
)
from sods.core.text import Text
from sods.core.values import record
from sods.store.db import bind_store, open_database
from sods.store.errors import (
  PathCollision,
  StoreError,
  UnknownReference,
)
from sods.store.layout import default_db_path
from sods.store.nar import (
  dump_path,
  dump_string,
  make_read_only,
  parse_nar,
  remove_path,
  restore_node,
)
from sods.store.refs import scan_references


@record
class PathInfo:
  '''Everything the store knows about a valid path.'''

  path: StorePath
  nar_hash: Hash
  nar_size: int
  deriver: StorePath | None
  references: frozenset[StorePath]
  registration_time: int
  ultimate: bool


@record
class VerifyIssue:
  '''One inconsistency found by ``verify``.'''

  path: StorePath
  message: str


@record
class GcResult:
  '''The outcome of a garbage collection.'''

  removed: tuple[StorePath, ...]
  bytes_freed: int


class Store(Protocol):
  '''The store interface shared by ``LocalStore`` and a future daemon client.'''

  store_dir: str

  def is_valid_path(self, path: StorePath) -> bool: ...

  def query_path_info(self, path: StorePath) -> PathInfo | None: ...

  def query_all_valid_paths(self) -> frozenset[StorePath]: ...

  def add_text_to_store(
    self, name: str, text: str | bytes | Text, *, references: Iterable[StorePath] = ()
  ) -> StorePath: ...

  def add_path_to_store(
    self,
    name: str,
    source: Path,
    *,
    recursive: bool = True,
    references: Iterable[StorePath] | None = None,
    content_hash: Hash | None = None,
  ) -> StorePath: ...

  def add_nar_to_store(
    self,
    name: str,
    nar: bytes,
    *,
    references: Iterable[StorePath] | None = None,
  ) -> StorePath: ...

  def add_data_to_store(
    self, name: str, data: bytes, *, executable: bool = False
  ) -> StorePath: ...

  def export_nar(self, path: StorePath) -> bytes: ...

  def import_nar(
    self,
    path: StorePath,
    nar: bytes,
    references: Iterable[StorePath],
    *,
    deriver: StorePath | None = None,
  ) -> PathInfo: ...

  def register_path(
    self,
    path: StorePath,
    references: frozenset[StorePath],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> PathInfo: ...

  def register_paths(
    self,
    outputs: Iterable[tuple[StorePath, frozenset[StorePath]]],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> tuple[PathInfo, ...]: ...

  def references(self, path: StorePath) -> frozenset[StorePath]: ...

  def referrers(self, path: StorePath) -> frozenset[StorePath]: ...

  def closure(self, paths: Iterable[StorePath]) -> frozenset[StorePath]: ...

  def verify(self) -> tuple[VerifyIssue, ...]: ...

  def collect_garbage(
    self, roots: Iterable[StorePath], *, collect_all: bool = False
  ) -> GcResult: ...


class LocalStore:
  '''A store backed by a directory and a SQLite database.'''

  def __init__(
    self,
    store_dir: str = DEFAULT_STORE_DIR,
    db_path: Path | str | None = None,
    *,
    cross_thread: bool = False,
  ) -> None:
    self.store_dir = store_dir
    self.db_path = Path(db_path) if db_path is not None else default_db_path()
    Path(self.store_dir).mkdir(parents=True, exist_ok=True)
    self._db = open_database(self.db_path, cross_thread=cross_thread)
    try:
      bind_store(self._db, self.store_dir)
    except BaseException:
      self._db.close()
      raise

  def close(self) -> None:
    '''Close the metadata database.'''
    self._db.close()

  def __enter__(self) -> LocalStore:
    return self

  def __exit__(self, *arguments: object) -> None:
    self.close()

  def is_valid_path(self, path: StorePath) -> bool:
    '''Return whether ``path`` is registered in this store.'''
    if path.store_dir != self.store_dir:
      return False
    row = self._db.execute(
      'SELECT 1 FROM ValidPaths WHERE path = ?', (str(path),)
    ).fetchone()
    return row is not None

  def query_path_info(self, path: StorePath) -> PathInfo | None:
    '''Return metadata for ``path``, or ``None`` if it is not valid.'''
    row = self._db.execute(
      'SELECT * FROM ValidPaths WHERE path = ?', (str(path),)
    ).fetchone()
    if row is None:
      return None
    deriver_row = row['deriver']
    return PathInfo(
      path=StorePath.parse(row['path'], self.store_dir),
      nar_hash=Hash.parse(row['nar_hash']),
      nar_size=int(row['nar_size']),
      deriver=(
        StorePath.parse(deriver_row, self.store_dir)
        if deriver_row is not None
        else None
      ),
      references=frozenset(self._references_for_id(int(row['id']))),
      registration_time=int(row['registration_time']),
      ultimate=bool(row['ultimate']),
    )

  def query_all_valid_paths(self) -> frozenset[StorePath]:
    '''Return every registered path.'''
    rows = self._db.execute('SELECT path FROM ValidPaths ORDER BY path').fetchall()
    return frozenset(StorePath.parse(row['path'], self.store_dir) for row in rows)

  def add_text_to_store(
    self,
    name: str,
    text: str | bytes | Text,
    *,
    references: Iterable[StorePath] = (),
  ) -> StorePath:
    '''Add a text file to the store, returning its path.'''
    if isinstance(text, Text):
      data = text.value.encode('utf-8')
      resolved_references = frozenset(references) | text.context
    elif isinstance(text, str):
      data = text.encode('utf-8')
      resolved_references = frozenset(references)
    elif isinstance(text, bytes):
      data = text
      resolved_references = frozenset(references)
    else:
      raise TypeError('text must be str, bytes, or Text')

    path = text_path(name, sha256(data), resolved_references, store_dir=self.store_dir)
    if path in resolved_references:
      raise StoreError('a text file cannot reference itself')
    self._validate_references(resolved_references)
    if self.is_valid_path(path):
      return path
    self._ensure_absent(path)

    nar = dump_string(data)
    self._write_file(path, data)
    try:
      self._register(path, sha256(nar), len(nar), resolved_references)
    except BaseException:
      remove_path(Path(path.path))
      raise
    return path

  def add_path_to_store(
    self,
    name: str,
    source: Path,
    *,
    recursive: bool = True,
    references: Iterable[StorePath] | None = None,
    content_hash: Hash | None = None,
  ) -> StorePath:
    '''Copy ``source`` into the store, returning its path.

    With ``recursive=True`` the path is a recursive fixed output (Nix's
    ``source`` type for SHA-256).  With ``recursive=False`` the source must be
    a regular file and the path is a flat fixed output.  If ``references`` is
    omitted, the source is scanned for known store paths.
    '''
    source = Path(source)
    if not source.exists() and not source.is_symlink():
      raise FileNotFoundError(source)
    if not recursive:
      if references is not None:
        raise ValueError('flat fixed outputs cannot carry references')
      if source.is_symlink() or not source.is_file():
        raise ValueError('flat fixed outputs must be regular files')
      return self.add_data_to_store(
        name,
        source.read_bytes(),
        executable=bool(source.stat().st_mode & stat.S_IXUSR),
        content_hash=content_hash,
      )
    return self.add_nar_to_store(
      name,
      dump_path(source),
      references=references,
      content_hash=content_hash,
    )

  def add_nar_to_store(
    self,
    name: str,
    nar: bytes,
    *,
    references: Iterable[StorePath] | None = None,
    content_hash: Hash | None = None,
  ) -> StorePath:
    '''Add a recursive NAR, scanning for references when none are declared.'''
    nar_digest = content_hash if content_hash is not None else sha256(nar)
    node = parse_nar(nar)
    temporary_root = Path(self.store_dir) / f'.sods-nar-{uuid4().hex}'
    temporary_root.mkdir(parents=True, mode=0o700)
    staged = temporary_root / 'staged'
    try:
      restore_node(node, staged)
      resolved_references = (
        scan_references(staged, self.query_all_valid_paths())
        if references is None
        else frozenset(references)
      )
      if nar_digest.algorithm is HashAlgorithm.SHA256:
        path = source_path(
          name, nar_digest, resolved_references, store_dir=self.store_dir
        )
      else:
        if resolved_references:
          raise StoreError(
            'recursive fixed outputs with non-SHA256 hashes cannot carry references'
          )
        path = fixed_output_path(
          name, nar_digest, recursive=True, store_dir=self.store_dir
        )
      if path in resolved_references:
        raise StoreError('a store path cannot reference itself')
      self._validate_references(resolved_references)
      if self.is_valid_path(path):
        return path
      self._ensure_absent(path)
      self._assert_references(staged, path, resolved_references)
      os.rename(staged, Path(path.path))
      final = Path(path.path)
      try:
        make_read_only(final)
        self._register(path, nar_digest, len(nar), resolved_references)
      except BaseException:
        remove_path(final)
        raise
      return path
    finally:
      if temporary_root.exists():
        remove_path(temporary_root)

  def add_data_to_store(
    self,
    name: str,
    data: bytes,
    *,
    executable: bool = False,
    content_hash: Hash | None = None,
  ) -> StorePath:
    '''Add a flat fixed-output regular file.'''
    path = fixed_output_path(
      name,
      content_hash if content_hash is not None else sha256(data),
      recursive=False,
      store_dir=self.store_dir,
    )
    if self.is_valid_path(path):
      return path
    self._ensure_absent(path)
    nar = dump_string(data, executable=executable)
    self._write_file(path, data)
    final = Path(path.path)
    try:
      os.chmod(final, 0o755 if executable else 0o644)
      make_read_only(final)
      self._register(path, sha256(nar), len(nar), frozenset())
    except BaseException:
      remove_path(final)
      raise
    return path

  def export_nar(self, path: StorePath) -> bytes:
    '''Return the NAR of a valid path in this store.'''
    if path.store_dir != self.store_dir:
      raise StoreError(f'path is in another store: {path}')
    if not self.is_valid_path(path):
      raise StoreError(f'path is not valid: {path}')
    return dump_path(Path(path.path))

  def import_nar(
    self,
    path: StorePath,
    nar: bytes,
    references: Iterable[StorePath],
    *,
    deriver: StorePath | None = None,
  ) -> PathInfo:
    '''Restore a NAR at an existing store path and register it.

    This is the receiving half of a remote-builder copy: the path is preserved
    rather than derived from the NAR, because build outputs are input-addressed.
    '''
    if path.store_dir != self.store_dir:
      raise StoreError(f'path is in another store: {path}')
    existing = self.query_path_info(path)
    if existing is not None:
      return existing
    resolved = frozenset(references)
    self._validate_references(resolved - {path})
    if deriver is not None and not self.is_valid_path(deriver):
      deriver = None
    final = Path(path.path)
    if final.exists() or final.is_symlink():
      raise PathCollision(f'path exists but is not registered: {final}')
    try:
      restore_node(parse_nar(nar), final)
      if sha256(dump_path(final)) != sha256(nar):
        raise StoreError(f'{path}: NAR does not match the restored tree')
      infos = self.register_paths(
        [(path, resolved)],
        deriver=deriver,
        allow_self_references=path in resolved,
      )
      return infos[0]
    except BaseException:
      if final.exists() or final.is_symlink():
        remove_path(final)
      raise

  def register_path(
    self,
    path: StorePath,
    references: frozenset[StorePath],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> PathInfo:
    '''Register one existing store object produced by a build.'''
    return self.register_paths(
      [(path, references)],
      deriver=deriver,
      ultimate=ultimate,
      allow_self_references=allow_self_references,
    )[0]

  def register_paths(
    self,
    outputs: Iterable[tuple[StorePath, frozenset[StorePath]]],
    *,
    deriver: StorePath | None = None,
    ultimate: bool = True,
    allow_self_references: bool = False,
  ) -> tuple[PathInfo, ...]:
    '''Register existing build outputs in one transaction.

    References may name sibling outputs; rows are inserted before the
    reference edges so that multi-output derivations work.  Input-addressed
    build outputs may reference themselves; fixed outputs and copied sources
    may not, because their path is derived from their content.
    '''
    entries = tuple(outputs)
    if not entries:
      raise StoreError('no outputs to register')
    for path, _references in entries:
      if path.store_dir != self.store_dir:
        raise StoreError(f'output is in another store: {path}')
      if self.is_valid_path(path):
        raise StoreError(f'output is already registered: {path}')
      final = Path(path.path)
      if not final.exists() and not final.is_symlink():
        raise StoreError(f'output is missing: {final}')

    prepared: list[tuple[StorePath, Hash, int, frozenset[StorePath]]] = []
    for path, references in entries:
      nar = dump_path(Path(path.path))
      prepared.append((path, sha256(nar), len(nar), references))
      make_read_only(Path(path.path))

    with self._db:
      ids: dict[StorePath, int] = {}
      for path, nar_hash, nar_size, _references in prepared:
        cursor = self._db.execute(
          '''INSERT INTO ValidPaths
                   (path, hash, nar_hash, nar_size, deriver,
                    registration_time, ultimate)
                   VALUES (?, ?, ?, ?, ?, ?, ?)''',
          (
            str(path),
            path.hash_bytes.hex(),
            nar_hash.render(),
            nar_size,
            str(deriver) if deriver is not None else None,
            int(time.time()),
            1 if ultimate else 0,
          ),
        )
        row_id = cursor.lastrowid
        if row_id is None:
          raise StoreError('could not register output')
        ids[path] = row_id
      for path, _nar_hash, _nar_size, references in prepared:
        for reference in references:
          if reference == path:
            if not allow_self_references:
              raise StoreError(
                'self-reference detected; hash rewriting is not implemented yet'
              )
          row = self._db.execute(
            'SELECT id FROM ValidPaths WHERE path = ?', (str(reference),)
          ).fetchone()
          if row is None:
            raise UnknownReference(f'unknown reference: {reference}')
          self._db.execute(
            'INSERT OR IGNORE INTO Refs (referrer, reference) VALUES (?, ?)',
            (ids[path], int(row['id'])),
          )

    infos: list[PathInfo] = []
    for path, _nar_hash, _nar_size, _references in prepared:
      info = self.query_path_info(path)
      if info is None:
        raise StoreError(f'output disappeared while registering: {path}')
      infos.append(info)
    return tuple(infos)

  def references(self, path: StorePath) -> frozenset[StorePath]:
    '''Return the direct references of ``path``.'''
    info = self.query_path_info(path)
    return info.references if info is not None else frozenset()

  def referrers(self, path: StorePath) -> frozenset[StorePath]:
    '''Return the paths that directly reference ``path``.'''
    row = self._db.execute(
      'SELECT id FROM ValidPaths WHERE path = ?', (str(path),)
    ).fetchone()
    if row is None:
      return frozenset()
    rows = self._db.execute(
      '''SELECT p.path FROM Refs r
               JOIN ValidPaths p ON p.id = r.referrer
               WHERE r.reference = ? ORDER BY p.path''',
      (int(row['id']),),
    ).fetchall()
    return frozenset(StorePath.parse(row['path'], self.store_dir) for row in rows)

  def closure(self, paths: Iterable[StorePath]) -> frozenset[StorePath]:
    '''Return ``paths`` plus everything reachable through references.'''
    start = frozenset(paths)
    for path in start:
      self._require_valid(path)
    seen: set[StorePath] = set()
    stack = list(start)
    while stack:
      current = stack.pop()
      if current in seen:
        continue
      seen.add(current)
      info = self.query_path_info(current)
      if info is None:
        continue
      for reference in info.references:
        if reference not in seen:
          stack.append(reference)
    return frozenset(seen)

  def verify(self) -> tuple[VerifyIssue, ...]:
    '''Check that every valid path's contents match its metadata.'''
    issues: list[VerifyIssue] = []
    for path in sorted(self.query_all_valid_paths(), key=str):
      info = self.query_path_info(path)
      if info is None:
        continue
      actual = Path(path.path)
      if not actual.exists() and not actual.is_symlink():
        issues.append(VerifyIssue(path, 'path is missing'))
        continue
      if actual.name != path.basename:
        issues.append(VerifyIssue(path, 'path name does not match its hash'))
      try:
        nar = dump_path(actual)
      except (OSError, StoreError, ValueError) as error:
        issues.append(VerifyIssue(path, f'cannot read path: {error}'))
        continue
      if sha256(nar) != info.nar_hash:
        issues.append(VerifyIssue(path, 'NAR hash mismatch'))
      if len(nar) != info.nar_size:
        issues.append(VerifyIssue(path, 'NAR size mismatch'))
      for reference in info.references:
        if not self.is_valid_path(reference):
          issues.append(VerifyIssue(path, f'reference is not valid: {reference}'))
      if info.deriver is not None and not self.is_valid_path(info.deriver):
        issues.append(VerifyIssue(path, f'deriver is not valid: {info.deriver}'))
    return tuple(issues)

  def collect_garbage(
    self, roots: Iterable[StorePath], *, collect_all: bool = False
  ) -> GcResult:
    '''Delete every valid path not reachable from ``roots``.

    An empty root set is refused unless ``collect_all=True`` is passed
    explicitly; deleting the entire store should never be the default.
    '''
    root_set = frozenset(roots)
    if collect_all and root_set:
      raise StoreError('collect_all cannot be combined with explicit roots')
    if not root_set and not collect_all:
      raise StoreError(
        'refusing to collect garbage with no roots; '
        'pass collect_all=True to delete every path'
      )
    for root in root_set:
      self._require_valid(root)
    live = frozenset() if collect_all else self.closure(root_set)
    dead = sorted(self.query_all_valid_paths() - live, key=str)
    removed: list[StorePath] = []
    freed = 0
    for path in dead:
      info = self.query_path_info(path)
      if info is None:
        continue
      remove_path(Path(path.path))
      with self._db:
        self._db.execute('DELETE FROM ValidPaths WHERE path = ?', (str(path),))
      removed.append(path)
      freed += info.nar_size
    return GcResult(tuple(removed), freed)

  def _write_file(self, path: StorePath, data: bytes) -> None:
    final = Path(path.path)
    temporary = final.parent / f'.sods-tmp-{uuid4().hex}'
    try:
      temporary.write_bytes(data)
      temporary.chmod(0o444)
      os.replace(temporary, final)
    except BaseException:
      temporary.unlink(missing_ok=True)
      raise

  def _register(
    self,
    path: StorePath,
    nar_hash: Hash,
    nar_size: int,
    references: frozenset[StorePath],
  ) -> None:
    try:
      with self._db:
        cursor = self._db.execute(
          '''INSERT INTO ValidPaths
                       (path, hash, nar_hash, nar_size, deriver,
                        registration_time, ultimate)
                       VALUES (?, ?, ?, ?, NULL, ?, 1)''',
          (
            str(path),
            path.hash_bytes.hex(),
            nar_hash.render(),
            nar_size,
            int(time.time()),
          ),
        )
        referrer_id = cursor.lastrowid
        if referrer_id is None:
          raise StoreError('could not register path')
        for reference in references:
          row = self._db.execute(
            'SELECT id FROM ValidPaths WHERE path = ?', (str(reference),)
          ).fetchone()
          if row is None:
            raise UnknownReference(f'unknown reference: {reference}')
          self._db.execute(
            'INSERT OR IGNORE INTO Refs (referrer, reference) VALUES (?, ?)',
            (referrer_id, int(row['id'])),
          )
    except sqlite3.IntegrityError as error:
      raise StoreError(f'path is already registered: {path}') from error

  def _references_for_id(self, path_id: int) -> tuple[StorePath, ...]:
    rows = self._db.execute(
      '''SELECT p.path FROM Refs r
               JOIN ValidPaths p ON p.id = r.reference
               WHERE r.referrer = ? ORDER BY p.path''',
      (path_id,),
    ).fetchall()
    return tuple(StorePath.parse(row['path'], self.store_dir) for row in rows)

  def _validate_references(self, references: Iterable[StorePath]) -> None:
    for reference in references:
      if not self.is_valid_path(reference):
        raise UnknownReference(f'unknown reference: {reference}')

  def _require_valid(self, path: StorePath) -> None:
    if not self.is_valid_path(path):
      raise UnknownReference(f'path is not valid: {path}')

  def _ensure_absent(self, path: StorePath) -> None:
    final = Path(path.path)
    if final.exists() or final.is_symlink():
      raise PathCollision(f'path exists but is not registered: {final}')

  def _assert_references(
    self,
    staged: Path,
    path: StorePath,
    references: frozenset[StorePath],
  ) -> None:
    candidates = set(self.query_all_valid_paths()) | {path}
    found = scan_references(staged, candidates)
    if path in found:
      raise StoreError('self-reference detected; hash rewriting is not implemented yet')
    missing = found - set(references)
    if missing:
      names = ', '.join(sorted(str(reference) for reference in missing))
      raise UnknownReference(f'unregistered reference(s): {names}')
