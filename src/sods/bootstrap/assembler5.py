'''The hex5 assembler seed artifact, written in hex4.'''

from __future__ import annotations

from sods.bootstrap.hex4 import assemble_hex4
from sods.bootstrap.hex5_assembler import HEX5_ASSEMBLER_HEX4
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX5_ASSEMBLER_BINARY = assemble_hex4(HEX5_ASSEMBLER_HEX4)
HEX5_ASSEMBLER_SHA256 = sha256(HEX5_ASSEMBLER_BINARY)

HEX5_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex5-assembler',
  architecture='x86_64-linux',
  source_file='hex5-assembler.hex4',
  sha256=HEX5_ASSEMBLER_SHA256,
  description='Hex5 assembler, written in hex4',
  source=HEX5_ASSEMBLER_HEX4,
  format='hex4',
)
