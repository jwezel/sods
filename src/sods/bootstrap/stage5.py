'''Stage5: a hex5 ELF that writes ``hex5`` using an .ascii directive.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex5 import assemble_hex5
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
.ascii "hex5\\n"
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


STAGE5_SOURCE = _hex_lines(_elf_header(_SIZE)) + '\n' + CODE_SOURCE
STAGE5_BINARY = assemble_hex5(STAGE5_SOURCE)
STAGE5_SHA256 = sha256(STAGE5_BINARY)

STAGE5_ARTIFACT = BootstrapArtifact(
  name='hex5-stage5',
  architecture='x86_64-linux',
  source_file='stage5.hex5',
  sha256=STAGE5_SHA256,
  description='Hex5 ELF that writes hex5 and exits 0',
  source=STAGE5_SOURCE,
  format='hex5',
)


def stage5_binary() -> bytes:
  '''Assemble the built-in hex5 source and verify its hash.'''
  binary = assemble_hex5(STAGE5_SOURCE)
  if sha256(binary) != STAGE5_SHA256:
    raise BootstrapError('built-in stage5 hash mismatch')
  return binary
