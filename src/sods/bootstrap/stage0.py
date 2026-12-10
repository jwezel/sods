'''The first stage0 artifact: a direct-exec ELF that exits with status 42.'''

from __future__ import annotations

import struct

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex0 import assemble_hex0
from sods.bootstrap.manifest import BootstrapArtifact, BootstrapSeed
from sods.core.hashing import sha256

# x86-64 Linux syscall ABI: _start: mov eax, 60; mov edi, 42; syscall.
_EXIT_CODE = bytes.fromhex('b83c000000' 'bf2a000000' '0f05')


def _elf_exit42() -> bytes:
  entry = 0x400078
  size = entry + len(_EXIT_CODE)
  ident = b'\x7fELF' + bytes([2, 1, 1, 0]) + b'\x00' * 8
  header = ident + struct.pack(
    '<HHIQQQIHHHHHH',
    2,  # ET_EXEC
    0x3E,  # x86-64
    1,  # version
    entry,
    0x40,  # program header offset
    0,  # section header offset
    0,  # flags
    0x40,  # ELF header size
    0x38,  # program header size
    1,  # one program header
    0,  # section header entry size
    0,  # section count
    0,  # string table index
  )
  program = struct.pack(
    '<IIQQQQQQ',
    1,  # PT_LOAD
    5,  # PF_R | PF_X
    0,  # file offset
    0x400000,  # virtual address
    0x400000,  # physical address
    size,
    size,
    0x1000,
  )
  return header + program + _EXIT_CODE


EXIT42_BINARY = _elf_exit42()
EXIT42_SHA256 = sha256(EXIT42_BINARY)


def _encode_hex0(data: bytes) -> str:
  lines = [
    ' '.join(f'{byte:02x}' for byte in data[index : index + 16])
    for index in range(0, len(data), 16)
  ]
  return '\n'.join(lines) + '\n'


EXIT42_HEX0 = _encode_hex0(EXIT42_BINARY)

STAGE0_ARTIFACT = BootstrapArtifact(
  name='hex0-exit42',
  architecture='x86_64-linux',
  source_file='exit42.hex0',
  sha256=EXIT42_SHA256,
  description='Direct-exec ELF that exits with status 42',
  source=EXIT42_HEX0,
)

SEED = BootstrapSeed(1, (STAGE0_ARTIFACT,))


def stage0_binary() -> bytes:
  '''Assemble the built-in stage0 source and verify its hash.'''
  binary = assemble_hex0(EXIT42_HEX0)
  if sha256(binary) != EXIT42_SHA256:
    raise BootstrapError('built-in stage0 hash mismatch')
  return binary
