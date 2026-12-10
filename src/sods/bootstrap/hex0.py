'''A minimal hex0 assembler.

hex0 is the first user-space bootstrap language: pairs of hexadecimal digits
become bytes, whitespace is ignored, and ``#`` starts a comment.  This Python
implementation builds the stage0 artifact without a C compiler or shell.
'''

from __future__ import annotations

from sods.bootstrap.errors import BootstrapError

_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')


def assemble_hex0(source: str) -> bytes:
  '''Assemble hex0 text into raw bytes.'''
  digits: list[str] = []
  for number, line in enumerate(source.splitlines(), 1):
    body = line.split('#', 1)[0]
    for character in body:
      if character.isspace():
        continue
      if character not in _HEX_DIGITS:
        raise BootstrapError(f'line {number}: invalid hex0 character {character!r}')
      digits.append(character)
  if len(digits) % 2 != 0:
    raise BootstrapError('hex0 input has an odd number of hex digits')
  return bytes(
    int(''.join(digits[index : index + 2]), 16) for index in range(0, len(digits), 2)
  )
