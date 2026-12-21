'''Local binary caches and substitute clients.'''

from __future__ import annotations

import bz2
import lzma
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from sods.core.hashing import sha256
from sods.core.storepath import StorePath
from sods.store.nar import dump_path, parse_nar, remove_path, restore_node
from sods.store.store import PathInfo, Store
from sods.store.errors import StoreError
from sods.subst.ed25519 import PublicKey, SigningKey
from sods.subst.errors import SignatureError, SubstituteError
from sods.subst.narinfo import NarInfo


class LocalBinaryCache:
  '''A directory containing narinfo files and NARs.'''

  def __init__(
    self,
    root: Path,
    *,
    signing_key: SigningKey | None = None,
    key_name: str = 'sods-cache-1',
  ) -> None:
    self.root = Path(root)
    self.nar_dir = self.root / 'nar'
    self.nar_dir.mkdir(parents=True, exist_ok=True)
    self.signing_key = signing_key
    self.key_name = key_name

  def add(self, store: Store, path: StorePath, *, compression: str = 'none') -> NarInfo:
    '''Publish one valid store path, optionally compressing its NAR.'''
    info = store.query_path_info(path)
    if info is None:
      raise SubstituteError(f'cannot cache invalid path: {path}')
    nar = dump_path(Path(path.path))
    nar_hash = sha256(nar)
    if nar_hash != info.nar_hash or len(nar) != info.nar_size:
      raise SubstituteError(f'store path is inconsistent: {path}')
    if compression == 'none':
      payload = nar
      suffix = '.nar'
    elif compression == 'xz':
      payload = lzma.compress(nar, preset=6)
      suffix = '.nar.xz'
    else:
      raise SubstituteError(f'unsupported compression: {compression}')
    file_hash = sha256(payload)
    filename = f'{nar_hash.base32()}{suffix}'
    (self.nar_dir / filename).write_bytes(payload)
    narinfo = NarInfo(
      store_path=path,
      url=f'nar/{filename}',
      nar_hash=nar_hash,
      nar_size=len(nar),
      references=tuple(sorted(info.references, key=str)),
      compression=compression,
      file_hash=file_hash,
      file_size=len(payload),
      deriver=info.deriver,
    )
    if self.signing_key is not None:
      narinfo = narinfo.sign(self.key_name, self.signing_key)
    (self.root / f'{path.hash_part}.narinfo').write_text(
      narinfo.render(), encoding='utf-8'
    )
    return narinfo

  def narinfo(self, path: StorePath) -> NarInfo:
    '''Read and parse the narinfo for ``path``.'''
    target = self.root / f'{path.hash_part}.narinfo'
    try:
      text = target.read_text(encoding='utf-8')
    except OSError as error:
      raise SubstituteError(f'cannot read narinfo: {error}') from error
    return NarInfo.parse(text)


class Substituter:
  '''Fetch NARs from one or more binary caches.'''

  def __init__(
    self,
    store: Store,
    base_urls: tuple[str, ...],
    *,
    keys: dict[str, PublicKey] | None = None,
    allow_unsigned: bool = False,
  ) -> None:
    self.store = store
    self.base_urls = base_urls
    self.keys = keys or {}
    self.allow_unsigned = allow_unsigned

  def fetch(
    self, path: StorePath, *, _seen: frozenset[StorePath] = frozenset()
  ) -> PathInfo:
    '''Fetch and register ``path``, recursively fetching its references.'''
    existing = self.store.query_path_info(path)
    if existing is not None:
      return existing
    if path in _seen:
      raise SubstituteError(f'cyclic substitute references at {path}')
    seen = _seen | {path}
    errors: list[str] = []
    for base in self.base_urls:
      try:
        return self._fetch_from(base, path, seen)
      except SignatureError:
        raise
      except (OSError, StoreError, SubstituteError) as error:
        errors.append(f'{base}: {error}')
        continue
    raise SubstituteError(f'no substitute for {path}: ' + '; '.join(errors))

  def _fetch_from(
    self, base: str, path: StorePath, seen: frozenset[StorePath]
  ) -> PathInfo:
    base = base.rstrip('/') + '/'
    narinfo_url = urllib.parse.urljoin(base, f'{path.hash_part}.narinfo')
    try:
      with urllib.request.urlopen(narinfo_url, timeout=60) as response:
        narinfo = NarInfo.parse(response.read().decode('utf-8'), self.store.store_dir)
    except (OSError, ValueError) as error:
      raise SubstituteError(f'cannot fetch narinfo: {error}') from error
    if narinfo.store_path != path:
      raise SubstituteError(f'narinfo is for {narinfo.store_path}, not {path}')
    if self.keys:
      if not narinfo.verify(self.keys):
        raise SignatureError(f'{path}: no valid cache signature')
    elif not self.allow_unsigned:
      raise SignatureError(
        f'{path}: no trusted public keys; pass --allow-unsigned for local caches'
      )

    for reference in narinfo.references:
      if reference != path:
        self.fetch(reference, _seen=seen)

    nar_url = urllib.parse.urljoin(base, narinfo.url)
    try:
      with urllib.request.urlopen(nar_url, timeout=120) as response:
        payload = response.read()
    except OSError as error:
      raise SubstituteError(f'cannot fetch NAR: {error}') from error
    if narinfo.file_size is not None and len(payload) != narinfo.file_size:
      raise SubstituteError(f'{path}: compressed file size mismatch')
    if narinfo.file_hash is not None and sha256(payload) != narinfo.file_hash:
      raise SubstituteError(f'{path}: compressed file hash mismatch')
    nar = _decompress(payload, narinfo.compression)
    if sha256(nar) != narinfo.nar_hash or len(nar) != narinfo.nar_size:
      raise SubstituteError(f'{path}: NAR hash or size mismatch')

    final = Path(path.path)
    if final.exists() or final.is_symlink():
      raise SubstituteError(f'output path already exists: {final}')
    try:
      restore_node(parse_nar(nar), final)
      deriver = narinfo.deriver
      if deriver is not None and not self.store.is_valid_path(deriver):
        deriver = None
      self.store.register_paths(
        [(path, frozenset(narinfo.references))],
        deriver=deriver,
        allow_self_references=True,
      )
    except BaseException:
      if final.exists() or final.is_symlink():
        remove_path(final)
      raise
    info = self.store.query_path_info(path)
    if info is None:
      raise SubstituteError(f'path was not registered: {path}')
    return info


def _decompress(payload: bytes, compression: str) -> bytes:
  if compression in ('none', ''):
    return payload
  if compression == 'xz':
    return lzma.decompress(payload)
  if compression == 'bzip2':
    return bz2.decompress(payload)
  if compression == 'zstd':
    try:
      from compression import zstd  # pyright: ignore[reportMissingImports]
    except ImportError as error:
      raise SubstituteError('zstd support is unavailable') from error
    return zstd.decompress(payload)
  raise SubstituteError(f'unsupported compression: {compression}')
