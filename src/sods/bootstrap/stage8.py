'''Stage8: a hex8 ELF that writes ``hex8`` using .equ symbols.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex8 import assemble_hex8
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
.ascii "hex8\\n"
.equ message_offset, message-0x400000
.equ message_pointer, message+4
.org 0x4000b0
.byte message_offset
.long message_pointer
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


STAGE8_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE8_BINARY = assemble_hex8(STAGE8_SOURCE)
STAGE8_SHA256 = sha256(STAGE8_BINARY)

STAGE8_ARTIFACT = BootstrapArtifact(
  name='hex8-stage8',
  architecture='x86_64-linux',
  source_file='stage8.hex8',
  sha256=STAGE8_SHA256,
  description='Hex8 ELF that writes hex8 and exits 0',
  source=STAGE8_SOURCE,
  format='hex8',
)


def stage8_binary() -> bytes:
  '''Assemble the built-in hex8 source and verify its hash.'''
  binary = assemble_hex8(STAGE8_SOURCE)
  if sha256(binary) != STAGE8_SHA256:
    raise BootstrapError('built-in stage8 hash mismatch')
  return binary
