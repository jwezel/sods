'''A minimal hex2 assembler: hex1 plus 64-bit absolute references.

``@name`` emits the absolute address ``0x400000 + label_offset``, matching the
stage ELF load address used by the bootstrap artifacts.
'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError

_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')
_LABEL_CHARS = frozenset(
  'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-'
)
_IMAGE_BASE = 0x400000


def _tokens(source: str) -> list[tuple[str, object]]:
  tokens: list[tuple[str, object]] = []
  for number, line in enumerate(source.splitlines(), 1):
    body = line.split('#', 1)[0].strip()
    if not body:
      continue
    if body.startswith(':'):
      name = body[1:].strip()
      if not name or any(character not in _LABEL_CHARS for character in name):
        raise BootstrapError(f'line {number}: invalid label {name!r}')
      tokens.append(('label', name))
      continue
    for token in body.split():
      if token.startswith('!') or token.startswith('@'):
        name = token[1:]
        if not name or any(character not in _LABEL_CHARS for character in name):
          raise BootstrapError(f'line {number}: invalid reference {token!r}')
        tokens.append(('relative' if token[0] == '!' else 'absolute', name))
      else:
        if len(token) != 2 or any(character not in _HEX_DIGITS for character in token):
          raise BootstrapError(f'line {number}: invalid hex byte {token!r}')
        tokens.append(('byte', int(token, 16)))
  return tokens


def assemble_hex2(source: str) -> bytes:
  '''Assemble hex2 text into raw bytes.'''
  tokens = _tokens(source)
  labels: dict[str, int] = {}
  offset = 0
  for kind, value in tokens:
    if kind == 'label':
      name = str(value)
      if name in labels:
        raise BootstrapError(f'duplicate label {name!r}')
      labels[name] = offset
    elif kind == 'byte':
      offset += 1
    elif kind == 'relative':
      offset += 4
    else:
      offset += 8

  output = bytearray()
  for kind, value in tokens:
    if kind == 'label':
      continue
    if kind == 'byte':
      output.append(int(str(value)))
      continue
    name = str(value)
    if name not in labels:
      raise BootstrapError(f'undefined label {name!r}')
    if kind == 'relative':
      output.extend(struct.pack('<i', labels[name] - (len(output) + 4)))
    else:
      output.extend(struct.pack('<Q', _IMAGE_BASE + labels[name]))
  return bytes(output)
