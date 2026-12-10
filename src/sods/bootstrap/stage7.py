'''Stage7: a hex7 ELF that writes ``hex7`` using label arithmetic.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex7 import assemble_hex7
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
.org 0x4000a0
:message
.ascii "hex7\\n"
.org 0x4000b0
.byte message-0x400000
.long message+4
'''

# Message at 0x4000a0, an offset byte and a 4-byte pointer after 0x4000b0.
_SIZE = 0xB5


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


STAGE7_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE7_BINARY = assemble_hex7(STAGE7_SOURCE)
STAGE7_SHA256 = sha256(STAGE7_BINARY)

STAGE7_ARTIFACT = BootstrapArtifact(
  name='hex7-stage7',
  architecture='x86_64-linux',
  source_file='stage7.hex7',
  sha256=STAGE7_SHA256,
  description='Hex7 ELF that writes hex7 and exits 0',
  source=STAGE7_SOURCE,
  format='hex7',
)


def stage7_binary() -> bytes:
  '''Assemble the built-in hex7 source and verify its hash.'''
  binary = assemble_hex7(STAGE7_SOURCE)
  if sha256(binary) != STAGE7_SHA256:
    raise BootstrapError('built-in stage7 hash mismatch')
  return binary
