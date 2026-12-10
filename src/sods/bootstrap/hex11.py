'''Hex11: flat assembly via hex10 plus a reference object linker.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex10 import assemble_hex10

_IMAGE_BASE = 0x400000
_MAGIC = b'SODSOBJ1'
_EXTERNAL = 1
_GLOBAL = 2


def assemble_hex11(source: str) -> bytes:
  '''Assemble flat hex11 source; object mode is implemented by the binary.'''
  return assemble_hex10(source)


def _parse_object(
  data: bytes,
) -> tuple[bytes, list[tuple[str, int, int]], list[tuple[int, int, int]]]:
  if len(data) < 28 or data[:8] != _MAGIC:
    raise BootstrapError('bad object magic')
  total, text_size, symbol_count, relocation_count = struct.unpack_from(
    '<IIII', data, 8
  )
  if total != len(data):
    raise BootstrapError('object size mismatch')
  position = 28
  text = data[position : position + text_size]
  position += text_size
  symbols: list[tuple[str, int, int]] = []
  for _ in range(symbol_count):
    if position + 2 > len(data):
      raise BootstrapError('truncated object')
    name_length = struct.unpack_from('<H', data, position)[0]
    position += 2
    name = data[position : position + name_length].decode()
    position += name_length
    offset = struct.unpack_from('<I', data, position)[0]
    position += 4
    flags = data[position]
    position += 1
    symbols.append((name, offset, flags))
  relocations: list[tuple[int, int, int]] = []
  for _ in range(relocation_count):
    if position + 9 > len(data):
      raise BootstrapError('truncated object')
    offset, symbol, kind = struct.unpack_from('<IIB', data, position)
    position += 9
    if symbol >= len(symbols):
      raise BootstrapError('bad symbol index')
    relocations.append((offset, symbol, kind))
  if position != len(data):
    raise BootstrapError('object size mismatch')
  return text, symbols, relocations


def link_hex11(objects: list[bytes]) -> bytes:
  '''Link SODSOBJ1 objects into a flat image at 0x400000.'''
  parsed = [_parse_object(item) for item in objects]
  bases: list[int] = []
  total = 0
  for text, _, _ in parsed:
    bases.append(total)
    total += len(text)
  output = bytearray(total)
  for index, (text, _, _) in enumerate(parsed):
    output[bases[index] : bases[index] + len(text)] = text
  globals_: dict[str, tuple[int, int]] = {}
  for object_index, (_, symbols, _) in enumerate(parsed):
    for name, offset, flags in symbols:
      if flags & _GLOBAL and not flags & _EXTERNAL:
        if name in globals_:
          raise BootstrapError(f'duplicate global {name!r}')
        globals_[name] = (object_index, offset)
  for object_index, (_, symbols, relocations) in enumerate(parsed):
    for offset, symbol_index, kind in relocations:
      name, symbol_offset, flags = symbols[symbol_index]
      if flags & _EXTERNAL:
        if name not in globals_:
          raise BootstrapError(f'undefined external {name!r}')
        symbol_object, symbol_offset = globals_[name]
      else:
        symbol_object = object_index
      symbol_value = _IMAGE_BASE + bases[symbol_object] + symbol_offset
      place = _IMAGE_BASE + bases[object_index] + offset
      at = bases[object_index] + offset
      if kind == 0:
        struct.pack_into('<I', output, at, symbol_value & 0xFFFFFFFF)
      elif kind == 1:
        struct.pack_into('<Q', output, at, symbol_value)
      elif kind == 2:
        struct.pack_into('<I', output, at, (symbol_value - (place + 4)) & 0xFFFFFFFF)
      elif kind == 3:
        displacement = symbol_value - (place + 1)
        if not -128 <= displacement <= 127:
          raise BootstrapError('short relocation out of range')
        output[at] = displacement & 0xFF
      else:
        raise BootstrapError(f'bad relocation kind {kind}')
  return bytes(output)
