'''Canonical s-expression serialisation.

Hashes are computed over canonical bytes, so the writer is deliberately
boring: no floats, no timestamps, no dict iteration order, no object addresses.
Everything is either a scalar, a sequence, a mapping, a store path, a hash, or a
record whose identity fields are sorted by name.
'''

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any, cast

from sods.core.errors import CanonicalError
from sods.core.hashing import Hash
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import Map


def write_canonical(value: object) -> bytes:
  '''Serialise ``value`` to canonical bytes.

  >>> write_canonical(["a", 1, True])
  b'("a" 1 #t)'
  '''
  parts: list[bytes] = []
  _write(value, parts)
  return b''.join(parts)


def _write(value: object, parts: list[bytes]) -> None:
  if value is None:
    parts.append(b'nil')
  elif isinstance(value, bool):
    parts.append(b'#t' if value else b'#f')
  elif isinstance(value, int):
    parts.append(str(value).encode('ascii'))
  elif isinstance(value, str):
    parts.append(_quote(value))
  elif isinstance(value, bytes):
    parts.append(b'#bytes:' + value.hex().encode('ascii'))
  elif isinstance(value, Text):
    parts.append(_quote(value.value))
  elif isinstance(value, StorePath):
    parts.append(_quote(str(value)))
  elif isinstance(value, Hash):
    parts.append(b'(hash ')
    parts.append(_quote(value.algorithm.value))
    parts.append(b' ')
    parts.append(_quote(value.hexdigest))
    parts.append(b')')
  elif isinstance(value, Map):
    _write_mapping(value.items(), parts)
  elif isinstance(value, Mapping):
    _write_mapping(value.items(), parts)
  elif isinstance(value, Enum):
    parts.append(_quote(value.value if isinstance(value.value, str) else value.name))
  elif isinstance(value, Sequence):
    parts.append(b'(')
    for index, item in enumerate(value):
      if index:
        parts.append(b' ')
      _write(item, parts)
    parts.append(b')')
  elif is_dataclass(value) and not isinstance(value, type):
    _write_record(value, parts)
  else:
    raise CanonicalError(f'no canonical form for {type(value).__name__}')


def _write_mapping(items: Iterable[tuple[object, object]], parts: list[bytes]) -> None:
  pairs = sorted(items, key=lambda pair: write_canonical(pair[0]))
  parts.append(b'(')
  for index, (key, value) in enumerate(pairs):
    if index:
      parts.append(b' ')
    parts.append(b'(')
    _write(key, parts)
    parts.append(b' ')
    _write(value, parts)
    parts.append(b')')
  parts.append(b')')


def _canonical_name(cls: type[object]) -> str:
  '''Return a stable name for a record type, rejecting local classes.'''
  explicit = getattr(cls, 'canonical_name', None)
  if isinstance(explicit, str) and explicit:
    return explicit
  qualname = cls.__qualname__
  if '<locals>' in qualname:
    raise CanonicalError(
      f'local class {qualname!r} has no stable canonical name; '
      'set canonical_name or move it to module scope'
    )
  return qualname


def _write_record(value: object, parts: list[bytes]) -> None:
  parts.append(b'(')
  parts.append(_canonical_name(type(value)).encode('utf-8'))
  for field in sorted(
    (field for field in fields(cast(Any, value)) if field.compare),
    key=lambda field: field.name,
  ):
    parts.append(b' (')
    parts.append(field.name.encode('utf-8'))
    parts.append(b' ')
    _write(getattr(value, field.name), parts)
    parts.append(b')')
  parts.append(b')')


def _quote(value: str) -> bytes:
  characters: list[str] = ['"']
  for character in value:
    codepoint = ord(character)
    if character == '\\':
      characters.append('\\\\')
    elif character == '"':
      characters.append('\\"')
    elif character == '\n':
      characters.append('\\n')
    elif character == '\t':
      characters.append('\\t')
    elif character == '\r':
      characters.append('\\r')
    elif codepoint < 0x20 or codepoint == 0x7F:
      characters.append(f'\\x{codepoint:02x}')
    else:
      characters.append(character)
  characters.append('"')
  return ''.join(characters).encode('utf-8')
