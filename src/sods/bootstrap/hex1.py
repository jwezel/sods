'''A minimal hex1 assembler: hex0 plus labels and relative references.

``:name`` defines a label at the current byte offset.  ``!name`` emits a signed
32-bit little-endian displacement from the end of the field to the label, which
matches x86 ``call rel32``/``lea rip``/``jmp rel32`` encoding.
'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError

_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')
_LABEL_CHARS = frozenset(
  'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-'
)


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
      if token.startswith('!'):
        name = token[1:]
        if not name or any(character not in _LABEL_CHARS for character in name):
          raise BootstrapError(f'line {number}: invalid reference {token!r}')
        tokens.append(('reference', name))
      else:
        if len(token) != 2 or any(character not in _HEX_DIGITS for character in token):
          raise BootstrapError(f'line {number}: invalid hex byte {token!r}')
        tokens.append(('byte', int(token, 16)))
  return tokens


def assemble_hex1(source: str) -> bytes:
  '''Assemble hex1 text into raw bytes.'''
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
    else:
      offset += 4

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
    displacement = labels[name] - (len(output) + 4)
    output.extend(struct.pack('<i', displacement))
  return bytes(output)
