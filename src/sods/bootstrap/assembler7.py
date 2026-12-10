'''The hex7 assembler seed artifact, written in hex6.'''

from __future__ import annotations

from sods.bootstrap.hex6 import assemble_hex6
from sods.bootstrap.hex7_assembler import HEX7_ASSEMBLER_HEX6
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX7_ASSEMBLER_BINARY = assemble_hex6(HEX7_ASSEMBLER_HEX6)
HEX7_ASSEMBLER_SHA256 = sha256(HEX7_ASSEMBLER_BINARY)

HEX7_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex7-assembler',
  architecture='x86_64-linux',
  source_file='hex7-assembler.hex6',
  sha256=HEX7_ASSEMBLER_SHA256,
  description='Hex7 assembler, written in hex6',
  source=HEX7_ASSEMBLER_HEX6,
  format='hex6',
)
