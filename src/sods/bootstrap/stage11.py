'''Stage11: a hex11 ELF that writes ``hex11`` using dot and forward symbols.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

CODE_SOURCE = '''b8 01 00 00 00
bf 01 00 00 00
be +message
ba 06 00 00 00
0f 05
b8 3c 00 00 00
31 ff
0f 05
.org 0x4000a0
:message
.ascii "hex11\\n"
.equ message_offset, message-0x400000
.equ here, .
.equ alias, later_offset
.equ later_offset, later-0x400000
.org 0x4000b0
.byte message_offset
.long here
.byte alias
.org 0x4000c0
:later
'''

# Message at 0x4000a0; dot/alias words at 0x4000b0; ``later`` at 0x4000c0.
_SIZE = 0xC0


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


STAGE11_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE11_BINARY = assemble_hex11(STAGE11_SOURCE)
STAGE11_SHA256 = sha256(STAGE11_BINARY)

STAGE11_ARTIFACT = BootstrapArtifact(
  name='hex11-stage11',
  architecture='x86_64-linux',
  source_file='stage11.hex11',
  sha256=STAGE11_SHA256,
  description='Hex11 ELF that writes hex11 and exits 0',
  source=STAGE11_SOURCE,
  format='hex11',
)


def stage11_binary() -> bytes:
  '''Assemble the built-in hex11 source and verify its hash.'''
  binary = assemble_hex11(STAGE11_SOURCE)
  if sha256(binary) != STAGE11_SHA256:
    raise BootstrapError('built-in stage11 hash mismatch')
  return binary
