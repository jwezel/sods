'''A minimal hex4 assembler: hex3 plus numeric data directives.

Directives: ``.byte N``, ``.word N``, ``.long N``, ``.quad N`` (decimal or
``0x`` hex), emitted little-endian.  All hex3 references remain available.
'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError

_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')
_LABEL_CHARS = frozenset(
  'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-'
)
_IMAGE_BASE = 0x400000
_DIRECTIVES = {'.byte': 1, '.word': 2, '.long': 4, '.quad': 8}


def _number(text: str) -> int:
  try:
    if text.lower().startswith('0x'):
      return int(text, 16)
    return int(text, 10)
  except ValueError as error:
    raise BootstrapError(f'invalid number {text!r}') from error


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
    parts = body.split()
    index = 0
    while index < len(parts):
      token = parts[index]
      if token in _DIRECTIVES:
        if index + 1 >= len(parts):
          raise BootstrapError(f'line {number}: {token} needs a value')
        value = _number(parts[index + 1])
        size = _DIRECTIVES[token]
        if not 0 <= value < (1 << (8 * size)):
          raise BootstrapError(f'line {number}: value out of range for {token}')
        tokens.append(('directive', (size, value)))
        index += 2
        continue
      if token[:1] in {'!', '@', '+', '~'}:
        name = token[1:]
        if not name or any(character not in _LABEL_CHARS for character in name):
          raise BootstrapError(f'line {number}: invalid reference {token!r}')
        kinds = {
          '!': 'relative',
          '@': 'absolute64',
          '+': 'absolute32',
          '~': 'short',
        }
        tokens.append((kinds[token[0]], name))
      else:
        if len(token) != 2 or any(character not in _HEX_DIGITS for character in token):
          raise BootstrapError(f'line {number}: invalid hex byte {token!r}')
        tokens.append(('byte', int(token, 16)))
      index += 1
  return tokens


def assemble_hex4(source: str) -> bytes:
  '''Assemble hex4 text into raw bytes.'''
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
    elif kind == 'directive':
      size, _ = value  # type: ignore[misc]
      offset += int(size)
    elif kind in {'relative', 'absolute32'}:
      offset += 4
    elif kind == 'absolute64':
      offset += 8
    else:
      offset += 1

  output = bytearray()
  for kind, value in tokens:
    if kind == 'label':
      continue
    if kind == 'byte':
      output.append(int(str(value)))
      continue
    if kind == 'directive':
      size, number = value  # type: ignore[misc]
      output.extend(int(number).to_bytes(int(size), 'little'))
      continue
    name = str(value)
    if name not in labels:
      raise BootstrapError(f'undefined label {name!r}')
    target = labels[name]
    if kind == 'relative':
      output.extend(struct.pack('<i', target - (len(output) + 4)))
    elif kind == 'absolute32':
      output.extend(struct.pack('<I', _IMAGE_BASE + target))
    elif kind == 'absolute64':
      output.extend(struct.pack('<Q', _IMAGE_BASE + target))
    else:
      displacement = target - (len(output) + 1)
      if not -128 <= displacement <= 127:
        raise BootstrapError(f'short jump out of range: {displacement}')
      output.append(displacement & 0xFF)
  return bytes(output)
