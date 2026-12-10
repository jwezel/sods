'''Stage1: a hex1 program assembled into a direct-exec ELF.

The program writes ``stage1\\n`` to stdout and exits 0.  It contains a label and
a RIP-relative ``lea``, so assembling it exercises hex1's labels and relative
references rather than just hex0 bytes.
'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex1 import assemble_hex1
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

CODE_SOURCE = '''b8 01 00 00 00
bf 01 00 00 00
48 8d 35 !message
ba 07 00 00 00
0f 05
b8 3c 00 00 00
31 ff
0f 05
:message
73 74 61 67 65 31 0a
'''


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


_CODE = assemble_hex1(CODE_SOURCE)
_SIZE = 0x78 + len(_CODE)
STAGE1_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE1_BINARY = assemble_hex1(STAGE1_SOURCE)
STAGE1_SHA256 = sha256(STAGE1_BINARY)

STAGE1_ARTIFACT = BootstrapArtifact(
  name='hex1-stage1',
  architecture='x86_64-linux',
  source_file='stage1.hex1',
  sha256=STAGE1_SHA256,
  description='Hex1 ELF that writes stage1 and exits 0',
  source=STAGE1_SOURCE,
  format='hex1',
)


def stage1_binary() -> bytes:
  '''Assemble the built-in hex1 source and verify its hash.'''
  binary = assemble_hex1(STAGE1_SOURCE)
  if sha256(binary) != STAGE1_SHA256:
    raise BootstrapError('built-in stage1 hash mismatch')
  return binary
