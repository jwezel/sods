'''A minimal hex10 assembler: hex9 plus a lazy symbol table.

``.equ`` may reference symbols defined later in the file, and ``.`` is the
current image address at the point of definition.  Circular references are
reported.  Include composition and all earlier features remain.
'''

from __future__ import annotations

import struct
from pathlib import Path

from sods.bootstrap.errors import BootstrapError

_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')
_DECIMAL_DIGITS = frozenset('0123456789')
_LABEL_CHARS = frozenset(
  'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-'
)
_IMAGE_BASE = 0x400000
_DIRECTIVES = {'.byte': 1, '.word': 2, '.long': 4, '.quad': 8}
_MAX_INCLUDE = 1 << 16
_MAX_DEPTH = 8
_MAX_EXPANDED = 1 << 20


def _number(text: str) -> int:
  try:
    if text.lower().startswith('0x'):
      return int(text, 16)
    return int(text, 10)
  except ValueError as error:
    raise BootstrapError(f'invalid number {text!r}') from error


def _is_number(text: str) -> bool:
  if text.lower().startswith('0x'):
    return len(text) > 2 and all(character in _HEX_DIGITS for character in text[2:])
  return bool(text) and all(character in _DECIMAL_DIGITS for character in text)


def _label(text: str) -> str:
  if not text or any(character not in _LABEL_CHARS for character in text):
    raise BootstrapError(f'invalid label {text!r}')
  return text


def _resolve_symbol(
  name: str,
  labels: dict[str, int],
  symbols: dict[str, tuple[str, int]],
  resolved: dict[str, int],
  resolving: set[str],
) -> int:
  if name in resolved:
    return resolved[name]
  if name in resolving:
    raise BootstrapError(f'circular symbol reference {name!r}')
  expression, location = symbols[name]
  resolving.add(name)
  value = _expression(expression, labels, symbols, location, resolved, resolving)
  resolving.remove(name)
  resolved[name] = value
  return value


def _expression(
  text: str,
  labels: dict[str, int],
  symbols: dict[str, tuple[str, int]],
  dot: int,
  resolved: dict[str, int],
  resolving: set[str],
) -> int:
  for index in range(len(text) - 1, 0, -1):
    if text[index] not in '+-':
      continue
    suffix = text[index + 1 :]
    if not _is_number(suffix):
      continue
    left = _expression(text[:index], labels, symbols, dot, resolved, resolving)
    value = _number(suffix)
    return left + value if text[index] == '+' else left - value
  if _is_number(text):
    return _number(text)
  if text == '.':
    return dot
  name = _label(text)
  if name in symbols:
    return _resolve_symbol(name, labels, symbols, resolved, resolving)
  if name not in labels:
    raise BootstrapError(f'undefined symbol {name!r}')
  return _IMAGE_BASE + labels[name]


def _ascii(text: str) -> bytes:
  if len(text) < 2 or not (text.startswith('"') and text.endswith('"')):
    raise BootstrapError(f'invalid string {text!r}')
  body = text[1:-1]
  output = bytearray()
  index = 0
  while index < len(body):
    character = body[index]
    if character != '\\':
      output.extend(character.encode('utf-8'))
      index += 1
      continue
    index += 1
    if index >= len(body):
      raise BootstrapError('trailing backslash in string')
    escape = body[index]
    if escape == 'n':
      output.append(0x0A)
    elif escape == 't':
      output.append(0x09)
    elif escape == '0':
      output.append(0)
    elif escape in {'\\', '"'}:
      output.extend(escape.encode('utf-8'))
    elif escape == 'x':
      digits = body[index + 1 : index + 3]
      if len(digits) != 2 or any(digit not in _HEX_DIGITS for digit in digits):
        raise BootstrapError(f'invalid hex escape {digits!r}')
      output.append(int(digits, 16))
      index += 2
    else:
      raise BootstrapError(f'invalid escape \\{escape}')
    index += 1
  return bytes(output)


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
      if token == '.equ':
        if index + 1 >= len(parts):
          raise BootstrapError(f'line {number}: .equ needs a name')
        entry = parts[index + 1]
        index += 2
        comma = entry.find(',')
        if comma >= 0:
          name = entry[:comma]
          expression = entry[comma + 1 :]
          if not expression:
            if index >= len(parts):
              raise BootstrapError(f'line {number}: .equ needs a value')
            expression = parts[index]
            index += 1
        else:
          name = entry
          if index >= len(parts):
            raise BootstrapError(f'line {number}: .equ needs a value')
          expression = parts[index]
          index += 1
        tokens.append(('equ', (_label(name), expression)))
        continue
      if token in {'.ascii', '.zero', '.org'}:
        if index + 1 >= len(parts):
          raise BootstrapError(f'line {number}: {token} needs a value')
        value = parts[index + 1]
        if token == '.ascii':
          tokens.append(('ascii', _ascii(value)))
        elif token == '.zero':
          count = _number(value)
          if count < 0:
            raise BootstrapError(f'line {number}: negative .zero')
          tokens.append(('zero', count))
        else:
          tokens.append(('org', _number(value)))
        index += 2
        continue
      if token in _DIRECTIVES:
        if index + 1 >= len(parts):
          raise BootstrapError(f'line {number}: {token} needs a value')
        size = _DIRECTIVES[token]
        tokens.append(('directive', (size, parts[index + 1])))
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


def _expand(source: str, depth: int = 0) -> str:
  if depth > _MAX_DEPTH:
    raise BootstrapError('include depth exceeded')
  output: list[str] = []
  total = 0
  lines = source.split('\n')
  for index, line in enumerate(lines):
    newline = index < len(lines) - 1
    stripped = line.lstrip(' \t\r')
    if stripped.startswith('.include') and len(stripped) > 8 and stripped[8] in ' \t':
      rest = stripped[8:].lstrip(' \t')
      if not rest.startswith('"'):
        raise BootstrapError('invalid include')
      end = rest.find('"', 1)
      if end < 0:
        raise BootstrapError('invalid include')
      path = rest[1:end]
      try:
        data = Path(path).read_text(encoding='utf-8')
      except OSError as error:
        raise BootstrapError(f'cannot open include {path!r}') from error
      if len(data.encode('utf-8')) > _MAX_INCLUDE:
        raise BootstrapError(f'include too large: {path!r}')
      piece = _expand(data, depth + 1)
      output.append(piece)
      total += len(piece)
    else:
      piece = line + ('\n' if newline else '')
      output.append(piece)
      total += len(piece)
    if total > _MAX_EXPANDED:
      raise BootstrapError('expanded input too large')
  return ''.join(output)


def assemble_hex10(source: str) -> bytes:
  '''Expand includes, then assemble hex10 text into raw bytes.'''
  return _assemble(_expand(source))


def _assemble(source: str) -> bytes:
  '''Assemble expanded hex10 text into raw bytes.'''
  tokens = _tokens(source)
  labels: dict[str, int] = {}
  symbols: dict[str, tuple[str, int]] = {}
  offset = 0
  for kind, value in tokens:
    if kind == 'label':
      name = str(value)
      if name in labels or name in symbols:
        raise BootstrapError(f'duplicate label {name!r}')
      labels[name] = offset
    elif kind == 'equ':
      name, expression = value  # type: ignore[misc]
      name = str(name)
      if name in labels or name in symbols:
        raise BootstrapError(f'duplicate symbol {name!r}')
      symbols[name] = (str(expression), _IMAGE_BASE + offset)
    elif kind == 'byte':
      offset += 1
    elif kind == 'directive':
      size, _ = value  # type: ignore[misc]
      offset += int(size)
    elif kind == 'ascii':
      offset += len(value)  # type: ignore[arg-type]
    elif kind == 'zero':
      offset += int(str(value))
    elif kind == 'org':
      address = int(str(value))
      if address < _IMAGE_BASE:
        raise BootstrapError('.org below image base')
      if address - _IMAGE_BASE < offset:
        raise BootstrapError('.org moves backwards')
      offset = address - _IMAGE_BASE
    elif kind in {'relative', 'absolute32'}:
      offset += 4
    elif kind == 'absolute64':
      offset += 8
    else:
      offset += 1

  output = bytearray()
  resolved: dict[str, int] = {}
  resolving: set[str] = set()
  for kind, value in tokens:
    if kind == 'label':
      continue
    if kind == 'equ':
      continue
    if kind == 'byte':
      output.append(int(str(value)))
      continue
    if kind == 'directive':
      size, expression = value  # type: ignore[misc]
      dot = _IMAGE_BASE + len(output)
      number = _expression(str(expression), labels, symbols, dot, resolved, resolving)
      width = int(size)
      if not 0 <= number < (1 << (8 * width)):
        raise BootstrapError(f'value out of range for {width}-byte field')
      output.extend(number.to_bytes(width, 'little'))
      continue
    if kind == 'ascii':
      output.extend(value)  # type: ignore[arg-type]
      continue
    if kind == 'zero':
      output.extend(b'\x00' * int(str(value)))
      continue
    if kind == 'org':
      target = int(str(value)) - _IMAGE_BASE
      if target < len(output):
        raise BootstrapError('.org moves backwards')
      output.extend(b'\x00' * (target - len(output)))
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
  for name in symbols:
    _resolve_symbol(name, labels, symbols, resolved, resolving)
  return bytes(output)
