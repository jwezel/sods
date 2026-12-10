'''Stage6: a hex6 ELF that writes ``hex6`` using .org and a label expression.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex6 import assemble_hex6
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
.ascii "hex6\\n"
.org 0x4000b0
.long message
'''

# Message at 0x4000a0, a 4-byte pointer to it at 0x4000b0.
_SIZE = 0xB4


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


STAGE6_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE6_BINARY = assemble_hex6(STAGE6_SOURCE)
STAGE6_SHA256 = sha256(STAGE6_BINARY)

STAGE6_ARTIFACT = BootstrapArtifact(
  name='hex6-stage6',
  architecture='x86_64-linux',
  source_file='stage6.hex6',
  sha256=STAGE6_SHA256,
  description='Hex6 ELF that writes hex6 and exits 0',
  source=STAGE6_SOURCE,
  format='hex6',
)


def stage6_binary() -> bytes:
  '''Assemble the built-in hex6 source and verify its hash.'''
  binary = assemble_hex6(STAGE6_SOURCE)
  if sha256(binary) != STAGE6_SHA256:
    raise BootstrapError('built-in stage6 hash mismatch')
  return binary
