'''Stage9: a hex9 ELF that writes ``hex9`` using .equ symbols.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex9 import assemble_hex9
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
.ascii "hex9\\n"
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


STAGE9_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE9_BINARY = assemble_hex9(STAGE9_SOURCE)
STAGE9_SHA256 = sha256(STAGE9_BINARY)

STAGE9_ARTIFACT = BootstrapArtifact(
  name='hex9-stage9',
  architecture='x86_64-linux',
  source_file='stage9.hex9',
  sha256=STAGE9_SHA256,
  description='Hex9 ELF that writes hex9 and exits 0',
  source=STAGE9_SOURCE,
  format='hex9',
)


def stage9_binary() -> bytes:
  '''Assemble the built-in hex9 source and verify its hash.'''
  binary = assemble_hex9(STAGE9_SOURCE)
  if sha256(binary) != STAGE9_SHA256:
    raise BootstrapError('built-in stage9 hash mismatch')
  return binary
