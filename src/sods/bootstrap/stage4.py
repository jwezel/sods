'''Stage4: a hex4 ELF that writes ``hex4`` using data directives.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex4 import assemble_hex4
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

CODE_SOURCE = '''b8 01 00 00 00
bf 01 00 00 00
be +message
ba 05 00 00 00
0f 05
b8 3c 00 00 00
31 ff
0f 05
:message
.byte 0x68
.byte 0x65
.byte 0x78
.byte 0x34
.byte 0x0a
'''

# 31 bytes of code plus the 5-byte message.
_SIZE = 0x78 + 36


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


STAGE4_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE4_BINARY = assemble_hex4(STAGE4_SOURCE)
STAGE4_SHA256 = sha256(STAGE4_BINARY)

STAGE4_ARTIFACT = BootstrapArtifact(
  name='hex4-stage4',
  architecture='x86_64-linux',
  source_file='stage4.hex4',
  sha256=STAGE4_SHA256,
  description='Hex4 ELF that writes hex4 and exits 0',
  source=STAGE4_SOURCE,
  format='hex4',
)


def stage4_binary() -> bytes:
  '''Assemble the built-in hex4 source and verify its hash.'''
  binary = assemble_hex4(STAGE4_SOURCE)
  if sha256(binary) != STAGE4_SHA256:
    raise BootstrapError('built-in stage4 hash mismatch')
  return binary
