'''The hex10 assembler seed artifact, written in hex9.'''

from __future__ import annotations

from sods.bootstrap.hex10_assembler import HEX10_ASSEMBLER_HEX9
from sods.bootstrap.hex9 import assemble_hex9
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX10_ASSEMBLER_BINARY = assemble_hex9(HEX10_ASSEMBLER_HEX9)
HEX10_ASSEMBLER_SHA256 = sha256(HEX10_ASSEMBLER_BINARY)

HEX10_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex10-assembler',
  architecture='x86_64-linux',
  source_file='hex10-assembler.hex9',
  sha256=HEX10_ASSEMBLER_SHA256,
  description='Hex10 assembler, written in hex9',
  source=HEX10_ASSEMBLER_HEX9,
  format='hex9',
)
