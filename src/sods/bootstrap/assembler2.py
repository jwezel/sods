'''The hex2 assembler seed artifact, written in hex1.'''

from __future__ import annotations

from sods.bootstrap.hex1 import assemble_hex1
from sods.bootstrap.hex2_assembler import HEX2_ASSEMBLER_HEX1
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX2_ASSEMBLER_BINARY = assemble_hex1(HEX2_ASSEMBLER_HEX1)
HEX2_ASSEMBLER_SHA256 = sha256(HEX2_ASSEMBLER_BINARY)

HEX2_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex2-assembler',
  architecture='x86_64-linux',
  source_file='hex2-assembler.hex1',
  sha256=HEX2_ASSEMBLER_SHA256,
  description='Hex2 assembler, written in hex1',
  source=HEX2_ASSEMBLER_HEX1,
  format='hex1',
)
