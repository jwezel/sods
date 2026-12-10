'''The hex6 assembler seed artifact, written in hex5.'''

from __future__ import annotations

from sods.bootstrap.hex5 import assemble_hex5
from sods.bootstrap.hex6_assembler import HEX6_ASSEMBLER_HEX5
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX6_ASSEMBLER_BINARY = assemble_hex5(HEX6_ASSEMBLER_HEX5)
HEX6_ASSEMBLER_SHA256 = sha256(HEX6_ASSEMBLER_BINARY)

HEX6_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex6-assembler',
  architecture='x86_64-linux',
  source_file='hex6-assembler.hex5',
  sha256=HEX6_ASSEMBLER_SHA256,
  description='Hex6 assembler, written in hex5',
  source=HEX6_ASSEMBLER_HEX5,
  format='hex5',
)
