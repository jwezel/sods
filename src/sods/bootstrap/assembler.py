'''The self-hosting hex1 assembler seed artifact.'''

from __future__ import annotations

from sods.bootstrap.hex0 import assemble_hex0
from sods.bootstrap.hex1_assembler import HEX1_ASSEMBLER_HEX0
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX1_ASSEMBLER_BINARY = assemble_hex0(HEX1_ASSEMBLER_HEX0)
HEX1_ASSEMBLER_SHA256 = sha256(HEX1_ASSEMBLER_BINARY)

HEX1_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex1-assembler',
  architecture='x86_64-linux',
  source_file='hex1-assembler.hex0',
  sha256=HEX1_ASSEMBLER_SHA256,
  description='Freestanding x86-64 hex1 assembler',
  source=HEX1_ASSEMBLER_HEX0,
  format='hex0',
)
