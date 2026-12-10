'''The hex8 assembler seed artifact, written in hex7.'''

from __future__ import annotations

from sods.bootstrap.hex7 import assemble_hex7
from sods.bootstrap.hex8_assembler import HEX8_ASSEMBLER_HEX7
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX8_ASSEMBLER_BINARY = assemble_hex7(HEX8_ASSEMBLER_HEX7)
HEX8_ASSEMBLER_SHA256 = sha256(HEX8_ASSEMBLER_BINARY)

HEX8_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex8-assembler',
  architecture='x86_64-linux',
  source_file='hex8-assembler.hex7',
  sha256=HEX8_ASSEMBLER_SHA256,
  description='Hex8 assembler, written in hex7',
  source=HEX8_ASSEMBLER_HEX7,
  format='hex7',
)
