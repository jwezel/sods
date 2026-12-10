'''The hex3 assembler seed artifact, written in hex2.'''

from __future__ import annotations

from sods.bootstrap.hex2 import assemble_hex2
from sods.bootstrap.hex3_assembler import HEX3_ASSEMBLER_HEX2
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX3_ASSEMBLER_BINARY = assemble_hex2(HEX3_ASSEMBLER_HEX2)
HEX3_ASSEMBLER_SHA256 = sha256(HEX3_ASSEMBLER_BINARY)

HEX3_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex3-assembler',
  architecture='x86_64-linux',
  source_file='hex3-assembler.hex2',
  sha256=HEX3_ASSEMBLER_SHA256,
  description='Hex3 assembler, written in hex2',
  source=HEX3_ASSEMBLER_HEX2,
  format='hex2',
)
