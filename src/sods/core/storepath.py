'''Store paths and the Nix store-path derivation algorithm.

A store path is ``<store-dir>/<hash-part>-<name>``.  The hash part is the first
20 bytes of ``sha256(type + ":" + rendered-hash + ":" + store-dir + ":" + name)``,
printed in Nix base32.  The store directory is part of the hash input, so it is
a system constant, not a runtime option.
'''

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from sods.core import base32
from sods.core.errors import InvalidStorePath
from sods.core.hashing import Hash, HashAlgorithm, compress, sha256

DEFAULT_STORE_DIR = '/sods/store'
HASH_PART_LENGTH = 32

_NAME_CHARS = frozenset(
  'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-._?='
)
_STORE_DIR_SEGMENT_RE = re.compile(r'^[A-Za-z0-9._+-]+$')


def valid_store_dir(store_dir: str) -> bool:
  '''Return whether ``store_dir`` is an absolute, normalized store path.'''
  if store_dir == '/' or not store_dir.startswith('/') or store_dir.endswith('/'):
    return False
  return all(
    segment not in {'.', '..'} and bool(_STORE_DIR_SEGMENT_RE.fullmatch(segment))
    for segment in store_dir[1:].split('/')
  )


def valid_name(name: str) -> bool:
  '''Return whether ``name`` is a legal store-path name.'''
  return name not in {'', '.', '..'} and all(
    character in _NAME_CHARS for character in name
  )


@dataclass(frozen=True, slots=True)
class StorePath:
  '''A fully determined store path.

  The value is identified by construction: equality is (store directory, hash
  part, name) equality, which is exactly intensional identity.  No interning
  table is kept; structural equality is sufficient because store paths are
  immutable and fully determined.
  '''

  hash_part: str
  name: str
  store_dir: str = field(default=DEFAULT_STORE_DIR)

  def __post_init__(self) -> None:
    if not valid_store_dir(self.store_dir):
      raise InvalidStorePath(f'invalid store directory: {self.store_dir!r}')
    if len(self.hash_part) != HASH_PART_LENGTH:
      raise InvalidStorePath(
        f'store-path hash parts are {HASH_PART_LENGTH} characters, '
        f'got {len(self.hash_part)}'
      )
    try:
      base32.decode_exact(self.hash_part, 20)
    except ValueError as error:
      raise InvalidStorePath(
        f'invalid store-path hash part: {self.hash_part!r}'
      ) from error
    if not valid_name(self.name):
      raise InvalidStorePath(f'invalid store-path name: {self.name!r}')

  @property
  def basename(self) -> str:
    '''Return ``<hash-part>-<name>``, the final path component.'''
    return f'{self.hash_part}-{self.name}'

  @property
  def path(self) -> str:
    '''Return the absolute store path.'''
    return f'{self.store_dir}/{self.basename}'

  @property
  def hash_bytes(self) -> bytes:
    '''Return the raw 20-byte hash part.'''
    return base32.decode_exact(self.hash_part, 20)

  def __str__(self) -> str:
    return self.path

  @classmethod
  def parse(cls, path: str, store_dir: str = DEFAULT_STORE_DIR) -> StorePath:
    '''Parse an absolute store path in ``store_dir``.'''
    prefix = f'{store_dir}/'
    if not path.startswith(prefix):
      raise InvalidStorePath(f'{path!r} is not in {store_dir!r}')
    basename = path[len(prefix) :]
    if len(basename) < HASH_PART_LENGTH + 2 or basename[HASH_PART_LENGTH] != '-':
      raise InvalidStorePath(f'{path!r} does not look like a store path')
    return cls(basename[:HASH_PART_LENGTH], basename[HASH_PART_LENGTH + 1 :], store_dir)


def make_type(
  type_: str,
  references: Iterable[StorePath] = (),
  *,
  self_reference: bool = False,
) -> str:
  '''Add reference annotations to a store-path type string.'''
  annotated = type_
  for reference in sorted(references, key=str):
    annotated += f':{reference}'
  if self_reference:
    annotated += ':self'
  return annotated


def make_store_path(
  type_: str,
  hash_: Hash,
  name: str,
  store_dir: str = DEFAULT_STORE_DIR,
) -> StorePath:
  '''Derive a store path from a type string, a hash, and a name.'''
  source = f'{type_}:{hash_.render()}:{store_dir}:{name}'.encode()
  hash_part = base32.encode(compress(sha256(source), 20))
  return StorePath(hash_part, name, store_dir)


def source_path(
  name: str,
  nar_hash: Hash,
  references: Iterable[StorePath] = (),
  *,
  self_reference: bool = False,
  store_dir: str = DEFAULT_STORE_DIR,
) -> StorePath:
  '''Derive the path of a recursive-SHA256 fixed output (a copied source).'''
  if nar_hash.algorithm is not HashAlgorithm.SHA256:
    raise ValueError('source paths require a SHA-256 NAR hash')
  type_ = make_type('source', references, self_reference=self_reference)
  return make_store_path(type_, nar_hash, name, store_dir)


def fixed_output_path(
  name: str,
  content_hash: Hash,
  *,
  recursive: bool = False,
  references: Iterable[StorePath] = (),
  self_reference: bool = False,
  store_dir: str = DEFAULT_STORE_DIR,
) -> StorePath:
  '''Derive the path of a fixed-output derivation.

  Flat hashes are the hash of the file contents; recursive hashes are NAR
  hashes of a path.  Only the recursive-SHA256 case gets a ``source`` path;
  everything else is folded into ``fixed:out:<prefix><algo>:<hex>:`` and then
  an ``output:out`` path.
  '''
  if recursive and content_hash.algorithm is HashAlgorithm.SHA256:
    return source_path(
      name,
      content_hash,
      references,
      self_reference=self_reference,
      store_dir=store_dir,
    )
  if references or self_reference:
    raise ValueError('flat fixed-output paths cannot carry references')
  prefix = 'r:' if recursive else ''
  type_hash = sha256(
    f'fixed:out:{prefix}{content_hash.algorithm}:{content_hash.hexdigest}:'.encode()
  )
  return make_store_path('output:out', type_hash, name, store_dir)


def output_path_name(drv_name: str, output: str) -> str:
  '''Return the store-path name for a derivation output.'''
  return drv_name if output == 'out' else f'{drv_name}-{output}'


def output_path(
  output: str,
  drv_hash: Hash,
  drv_name: str,
  store_dir: str = DEFAULT_STORE_DIR,
) -> StorePath:
  '''Derive an input-addressed output path from a derivation hash.'''
  return make_store_path(
    f'output:{output}', drv_hash, output_path_name(drv_name, output), store_dir
  )


def text_path(
  name: str,
  content_hash: Hash,
  references: Iterable[StorePath] = (),
  *,
  self_reference: bool = False,
  store_dir: str = DEFAULT_STORE_DIR,
) -> StorePath:
  '''Derive the path of a ``builtins.toFile``-style text file.'''
  type_ = make_type('text', references, self_reference=self_reference)
  return make_store_path(type_, content_hash, name, store_dir)
