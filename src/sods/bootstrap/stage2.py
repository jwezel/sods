'''Stage2: a hex2 ELF that writes ``hex2`` using an absolute address.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex2 import assemble_hex2
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

CODE_SOURCE = '''b8 01 00 00 00
bf 01 00 00 00
48 be @message
ba 05 00 00 00
0f 05
b8 3c 00 00 00
31 ff
0f 05
:message
68 65 78 32 0a
'''

# 5+5+10+5+2+5+2+2 bytes of code plus the 5-byte message.
_SIZE = 0x78 + 41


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


STAGE2_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE2_BINARY = assemble_hex2(STAGE2_SOURCE)
STAGE2_SHA256 = sha256(STAGE2_BINARY)

STAGE2_ARTIFACT = BootstrapArtifact(
  name='hex2-stage2',
  architecture='x86_64-linux',
  source_file='stage2.hex2',
  sha256=STAGE2_SHA256,
  description='Hex2 ELF that writes hex2 and exits 0',
  source=STAGE2_SOURCE,
  format='hex2',
)


def stage2_binary() -> bytes:
  '''Assemble the built-in hex2 source and verify its hash.'''
  binary = assemble_hex2(STAGE2_SOURCE)
  if sha256(binary) != STAGE2_SHA256:
    raise BootstrapError('built-in stage2 hash mismatch')
  return binary
