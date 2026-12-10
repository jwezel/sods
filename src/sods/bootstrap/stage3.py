'''Stage3: a hex3 ELF that writes ``hex3`` using short and absolute32 refs.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex3 import assemble_hex3
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

CODE_SOURCE = '''eb ~start
90
:start
b8 01 00 00 00
bf 01 00 00 00
be +message
ba 05 00 00 00
0f 05
b8 3c 00 00 00
31 ff
0f 05
:message
68 65 78 33 0a
'''

# 2-byte short jump + 1-byte skipped nop + 31 bytes of code + 5-byte message.
_SIZE = 0x78 + 39


def _elf_header(size: int, entry: int = 0x400078) -> bytes:
  ident = b'\x7fELF' + bytes([2, 1, 1, 0]) + b'\x00' * 8
  header = ident + struct.pack(
    '<HHIQQQIHHHHHH',
    2,
    0x3E,
    1,
    entry,
    0x40,
    0,
    0,
    0x40,
    0x38,
    1,
    0,
    0,
    0,
  )
  program = struct.pack(
    '<IIQQQQQQ',
    1,
    5,
    0,
    0x400000,
    0x400000,
    size,
    size,
    0x1000,
  )
  return header + program


def _hex_lines(data: bytes) -> str:
  return '\n'.join(
    ' '.join(f'{byte:02x}' for byte in data[index : index + 16])
    for index in range(0, len(data), 16)
  )


STAGE3_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE3_BINARY = assemble_hex3(STAGE3_SOURCE)
STAGE3_SHA256 = sha256(STAGE3_BINARY)

STAGE3_ARTIFACT = BootstrapArtifact(
  name='hex3-stage3',
  architecture='x86_64-linux',
  source_file='stage3.hex3',
  sha256=STAGE3_SHA256,
  description='Hex3 ELF that writes hex3 and exits 0',
  source=STAGE3_SOURCE,
  format='hex3',
)


def stage3_binary() -> bytes:
  '''Assemble the built-in hex3 source and verify its hash.'''
  binary = assemble_hex3(STAGE3_SOURCE)
  if sha256(binary) != STAGE3_SHA256:
    raise BootstrapError('built-in stage3 hash mismatch')
  return binary
