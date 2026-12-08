'''Nix-compatible base32.

Nix and Guix print hashes with a 32-character alphabet that omits vowels and
other easily confused letters, most-significant group last.  The same encoding
is used for store-path hash parts and for hash literals in package
definitions, so it is part of the reproducibility contract.
'''

from __future__ import annotations

from sods.core.errors import Base32Error

ALPHABET = '0123456789abcdfghijklmnpqrsvwxyz'
ALPHABET_SET = frozenset(ALPHABET)
_INDEX = {character: index for index, character in enumerate(ALPHABET)}


def encoded_length(byte_length: int) -> int:
  '''Return the number of base32 characters needed for ``byte_length`` bytes.

  >>> encoded_length(0)
  0
  >>> encoded_length(20)
  32
  >>> encoded_length(32)
  52
  '''
  if byte_length < 0:
    raise ValueError('byte length must not be negative')
  return (byte_length * 8 + 4) // 5


def encode(data: bytes) -> str:
  '''Encode bytes in Nix base32.

  >>> encode(b"")
  ''
  '''
  character_count = encoded_length(len(data))
  characters: list[str] = []
  for position in range(character_count - 1, -1, -1):
    bit = position * 5
    byte, shift = divmod(bit, 8)
    value = data[byte] >> shift
    if byte + 1 < len(data):
      value |= data[byte + 1] << (8 - shift)
    characters.append(ALPHABET[value & 0x1F])
  return ''.join(characters)


def decode(text: str) -> bytes:
  '''Decode a Nix base32 string, rejecting non-canonical trailing bits.'''
  unknown = set(text) - ALPHABET_SET
  if unknown:
    raise Base32Error(f'invalid base32 character(s): {sorted(unknown)!r}')
  byte_length = (len(text) * 5) // 8
  if len(text) != encoded_length(byte_length):
    raise Base32Error(f'invalid base32 length: {len(text)}')
  data = bytearray(byte_length)
  for position, character in enumerate(reversed(text)):
    value = _INDEX[character]
    bit = position * 5
    byte, shift = divmod(bit, 8)
    data[byte] |= (value << shift) & 0xFF
    if shift:
      if byte + 1 < byte_length:
        data[byte + 1] |= value >> (8 - shift)
      elif value >> (8 - shift):
        raise Base32Error('non-canonical base32: trailing bits are set')
  return bytes(data)


def decode_exact(text: str, byte_length: int) -> bytes:
  '''Decode ``text`` and require it to represent exactly ``byte_length`` bytes.'''
  expected = encoded_length(byte_length)
  if len(text) != expected:
    raise Base32Error(f'expected {expected} base32 characters, got {len(text)}')
  data = decode(text)
  if len(data) != byte_length:
    raise Base32Error(f'expected {byte_length} decoded bytes, got {len(data)}')
  return data
