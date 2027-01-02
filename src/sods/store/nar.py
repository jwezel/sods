'''The Nix archive (NAR) format.

A NAR is a deterministic serialisation of a file-system tree.  It contains no
timestamps, owners, or group names, which is what makes it usable as a content
hash.  The format is byte-exact with Nix:

    str  = uint64-le-length data zero-padding-to-8
    nar  = str("nix-archive-1") node
    node = "(" "type" "regular" [ "executable" "" ] "contents" str ")"
         | "(" "type" "directory" entry* ")"
         | "(" "type" "symlink" "target" str ")"
    entry = "entry" "(" "name" str "node" node ")"

Only regular files, directories, and symlinks are representable.  Everything
else is rejected rather than silently dropped.
'''

from __future__ import annotations

import os
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

from sods.core.hashing import Hash, sha256
from sods.store.errors import NarError

MAGIC = b'nix-archive-1'
PADDING = 8
# Restored store objects get 1980-01-01T00:00:00Z rather than mtime 1: old
# timestamps still keep sources older than generated build files, while zip
# producers (setuptools wheels and sdists) reject anything before 1980.
_RESTORED_MTIME = 315532800


def write_string(value: bytes) -> bytes:
  '''Serialise one little-endian-length-prefixed, padded NAR string.'''
  padding = (-len(value)) % PADDING
  return len(value).to_bytes(8, 'little') + value + b'\0' * padding


@dataclass(frozen=True, slots=True)
class NarRegular:
  '''A regular file.'''

  contents: bytes
  executable: bool = False


@dataclass(frozen=True, slots=True)
class NarSymlink:
  '''A symbolic link.'''

  target: str


@dataclass(frozen=True, slots=True)
class NarDirectory:
  '''A directory whose entries are sorted by raw name bytes and unique.'''

  entries: tuple[NarEntry, ...]

  def __post_init__(self) -> None:
    ordered = tuple(sorted(self.entries, key=lambda entry: os.fsencode(entry.name)))
    names = [entry.name for entry in ordered]
    if len(set(names)) != len(names):
      raise NarError('duplicate NAR entry name')
    object.__setattr__(self, 'entries', ordered)


NarNode: TypeAlias = NarRegular | NarSymlink | NarDirectory


@dataclass(frozen=True, slots=True)
class NarEntry:
  '''One named child of a directory.'''

  name: str
  node: NarNode


class _Writer:
  __slots__ = ('parts',)

  def __init__(self) -> None:
    self.parts: list[bytes] = []

  def string(self, value: bytes) -> None:
    self.parts.append(write_string(value))

  def bytes(self) -> bytes:
    return b''.join(self.parts)


def _write_node(writer: _Writer, node: NarNode) -> None:
  writer.string(b'(')
  writer.string(b'type')
  if isinstance(node, NarRegular):
    writer.string(b'regular')
    if node.executable:
      writer.string(b'executable')
      writer.string(b'')
    writer.string(b'contents')
    writer.string(node.contents)
  elif isinstance(node, NarDirectory):
    writer.string(b'directory')
    for entry in node.entries:
      writer.string(b'entry')
      writer.string(b'(')
      writer.string(b'name')
      writer.string(os.fsencode(entry.name))
      writer.string(b'node')
      _write_node(writer, entry.node)
      writer.string(b')')
  elif isinstance(node, NarSymlink):
    writer.string(b'symlink')
    writer.string(b'target')
    writer.string(os.fsencode(node.target))
  else:
    raise NarError(f'unsupported NAR node: {type(node).__name__}')
  writer.string(b')')


def dump_node(node: NarNode) -> bytes:
  '''Serialise an in-memory tree to NAR bytes.'''
  writer = _Writer()
  writer.string(MAGIC)
  _write_node(writer, node)
  return writer.bytes()


def dump_string(contents: bytes, *, executable: bool = False) -> bytes:
  '''Serialise ``contents`` as a NAR regular file.'''
  return dump_node(NarRegular(contents, executable))


def node_from_path(path: Path) -> NarNode:
  '''Read a file-system object into the NAR tree.'''
  path = Path(path)
  try:
    status = os.lstat(path)
  except OSError as error:
    raise NarError(f'cannot stat {path}: {error}') from error
  if stat.S_ISREG(status.st_mode):
    try:
      contents = path.read_bytes()
    except OSError as error:
      raise NarError(f'cannot read {path}: {error}') from error
    return NarRegular(contents, bool(status.st_mode & stat.S_IXUSR))
  if stat.S_ISDIR(status.st_mode):
    try:
      with os.scandir(path) as entries:
        names = [entry.name for entry in entries]
    except OSError as error:
      raise NarError(f'cannot read directory {path}: {error}') from error
    names.sort(key=os.fsencode)
    return NarDirectory(
      tuple(NarEntry(name, node_from_path(path / name)) for name in names)
    )
  if stat.S_ISLNK(status.st_mode):
    try:
      target = os.readlink(path)
    except OSError as error:
      raise NarError(f'cannot read symlink {path}: {error}') from error
    return NarSymlink(target)
  raise NarError(f'unsupported file type at {path}')


def dump_path(path: Path) -> bytes:
  '''Serialise a file-system object to NAR bytes.'''
  return dump_node(node_from_path(path))


def nar_hash(data: bytes) -> Hash:
  '''Return the SHA-256 hash of NAR bytes.'''
  return sha256(data)


class _Reader:
  __slots__ = ('data', 'position')

  def __init__(self, data: bytes) -> None:
    self.data = data
    self.position = 0

  def read(self, count: int) -> bytes:
    end = self.position + count
    if end > len(self.data):
      raise NarError('truncated NAR')
    value = self.data[self.position : end]
    self.position = end
    return value

  def read_string(self) -> bytes:
    length = int.from_bytes(self.read(8), 'little')
    value = self.read(length)
    padding = (-length) % PADDING
    if any(self.read(padding)):
      raise NarError('non-zero NAR padding')
    return value


def parse_nar(data: bytes) -> NarNode:
  '''Parse NAR bytes into an in-memory tree.'''
  reader = _Reader(data)
  if reader.read_string() != MAGIC:
    raise NarError('not a NAR archive')
  node = _read_node(reader)
  if reader.position != len(data):
    raise NarError('trailing data after NAR archive')
  return node


def _read_node(reader: _Reader) -> NarNode:
  if reader.read_string() != b'(':
    raise NarError("expected '('")
  if reader.read_string() != b'type':
    raise NarError("expected 'type'")
  kind = reader.read_string()
  if kind == b'regular':
    executable = False
    token = reader.read_string()
    if token == b'executable':
      if reader.read_string() != b'':
        raise NarError('executable marker must be an empty string')
      executable = True
      token = reader.read_string()
    if token != b'contents':
      raise NarError("expected 'contents'")
    contents = reader.read_string()
    node: NarNode = NarRegular(contents, executable)
  elif kind == b'directory':
    entries: list[NarEntry] = []
    while True:
      token = reader.read_string()
      if token == b')':
        return NarDirectory(tuple(entries))
      if token != b'entry':
        raise NarError("expected 'entry' or ')'")
      if reader.read_string() != b'(':
        raise NarError("expected '(' after 'entry'")
      if reader.read_string() != b'name':
        raise NarError("expected 'name'")
      name = os.fsdecode(reader.read_string())
      if reader.read_string() != b'node':
        raise NarError("expected 'node'")
      child = _read_node(reader)
      if reader.read_string() != b')':
        raise NarError("expected ')' after entry")
      entries.append(NarEntry(name, child))
  elif kind == b'symlink':
    if reader.read_string() != b'target':
      raise NarError("expected 'target'")
    node = NarSymlink(os.fsdecode(reader.read_string()))
  else:
    raise NarError(f'unknown NAR node type: {kind!r}')
  if reader.read_string() != b')':
    raise NarError("expected ')'")
  return node


def _valid_entry_name(name: str) -> bool:
  return name not in {'', '.', '..'} and '/' not in name and '\0' not in name


def restore_node(node: NarNode, destination: Path, *, read_only: bool = False) -> None:
  '''Materialise a NAR tree at ``destination``, which must not exist.'''
  destination = Path(destination)
  if destination.exists() or destination.is_symlink():
    raise NarError(f'destination already exists: {destination}')
  _restore(node, destination, read_only)


def _restore(node: NarNode, destination: Path, read_only: bool) -> None:
  if isinstance(node, NarRegular):
    destination.write_bytes(node.contents)
    if node.executable:
      destination.chmod(0o555 if read_only else 0o755)
    else:
      destination.chmod(0o444 if read_only else 0o644)
    os.utime(destination, (_RESTORED_MTIME, _RESTORED_MTIME))
  elif isinstance(node, NarDirectory):
    destination.mkdir()
    for entry in node.entries:
      if not _valid_entry_name(entry.name):
        raise NarError(f'invalid NAR entry name: {entry.name!r}')
      _restore(entry.node, destination / entry.name, read_only)
    destination.chmod(0o555 if read_only else 0o755)
    os.utime(destination, (_RESTORED_MTIME, _RESTORED_MTIME))
  elif isinstance(node, NarSymlink):
    os.symlink(node.target, destination)
  else:
    raise NarError(f'unsupported NAR node: {type(node).__name__}')


def make_read_only(root: Path) -> None:
  '''Make a store object read-only, bottom-up.'''
  root = Path(root)
  if root.is_symlink():
    return
  if root.is_dir():
    for child in root.iterdir():
      make_read_only(child)
    root.chmod(0o555)
  else:
    mode = 0o555 if os.stat(root).st_mode & stat.S_IXUSR else 0o444
    root.chmod(mode)


def make_writable(root: Path) -> None:
  '''Make a store object writable so it can be deleted.'''
  root = Path(root)
  if root.is_symlink():
    return
  if root.is_dir():
    root.chmod(0o755)
    for child in root.iterdir():
      make_writable(child)
  else:
    root.chmod(0o644)


def remove_path(root: Path) -> None:
  '''Delete a store object, undoing read-only permissions first.'''
  root = Path(root)
  if root.is_symlink() or root.is_file():
    root.unlink()
  elif root.is_dir():
    make_writable(root)
    shutil.rmtree(root)
  elif root.exists():
    raise NarError(f'cannot remove unsupported path: {root}')
