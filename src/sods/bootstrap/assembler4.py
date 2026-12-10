'''The hex4 assembler seed artifact, written in hex3.'''

from __future__ import annotations

from sods.bootstrap.hex3 import assemble_hex3
from sods.bootstrap.hex4_assembler import HEX4_ASSEMBLER_HEX3
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX4_ASSEMBLER_BINARY = assemble_hex3(HEX4_ASSEMBLER_HEX3)
HEX4_ASSEMBLER_SHA256 = sha256(HEX4_ASSEMBLER_BINARY)

HEX4_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex4-assembler',
  architecture='x86_64-linux',
  source_file='hex4-assembler.hex3',
  sha256=HEX4_ASSEMBLER_SHA256,
  description='Hex4 assembler, written in hex3',
  source=HEX4_ASSEMBLER_HEX3,
  format='hex3',
)
