'''The hex9 assembler seed artifact, written in hex8.'''

from __future__ import annotations

from sods.bootstrap.hex8 import assemble_hex8
from sods.bootstrap.hex9_assembler import HEX9_ASSEMBLER_HEX8
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX9_ASSEMBLER_BINARY = assemble_hex8(HEX9_ASSEMBLER_HEX8)
HEX9_ASSEMBLER_SHA256 = sha256(HEX9_ASSEMBLER_BINARY)

HEX9_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex9-assembler',
  architecture='x86_64-linux',
  source_file='hex9-assembler.hex8',
  sha256=HEX9_ASSEMBLER_SHA256,
  description='Hex9 assembler, written in hex8',
  source=HEX9_ASSEMBLER_HEX8,
  format='hex8',
)
