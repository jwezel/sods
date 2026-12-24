'''Reference discovery for store objects.

Nix does not parse store objects to find dependencies.  It searches the raw
bytes for the 32-character hash part of every known store path.  That is
approximate in principle and exact enough in practice, because a collision would
require finding a valid base32 hash of a store path the producer never used.
'''

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

from sods.core.base32 import ALPHABET
from sods.core.storepath import StorePath

HASH_PART_LENGTH = 32

# A candidate hash part can only occur inside a run of base32 characters.  Use
# a regular expression to find those runs at C speed instead of testing every
# byte offset in Python, which is far too slow for multi-gigabyte outputs.
_HASH_PART_RUN = re.compile(
  b'['
  + re.escape(ALPHABET.encode('ascii'))
  + b']{'
  + str(HASH_PART_LENGTH).encode('ascii')
  + b',}'
)


def scan_references(
  root: Path,
  candidates: Iterable[StorePath],
  *,
  exclude: StorePath | None = None,
) -> frozenset[StorePath]:
  '''Return the candidates whose hash parts occur in ``root``.

  Regular-file contents and symlink targets are both scanned; symlinks are
  not followed.  Directories are traversed without following links.
  '''
  by_hash_part = {
    path.hash_part.encode('ascii'): path for path in candidates if path != exclude
  }
  if not by_hash_part:
    return frozenset()
  found: set[StorePath] = set()
  for blob in _scannable_blobs(Path(root)):
    for run in _HASH_PART_RUN.finditer(blob):
      text = run.group(0)
      for offset in range(len(text) - HASH_PART_LENGTH + 1):
        match = by_hash_part.get(text[offset : offset + HASH_PART_LENGTH])
        if match is not None:
          found.add(match)
  return frozenset(found)


def _scannable_blobs(root: Path) -> Iterator[bytes]:
  '''Yield file contents and symlink targets under ``root``.'''
  if root.is_symlink():
    yield os.fsencode(os.readlink(root))
    return
  if root.is_file():
    yield root.read_bytes()
    return
  if root.is_dir():
    with os.scandir(root) as entries:
      for entry in entries:
        yield from _scannable_blobs(Path(entry.path))
