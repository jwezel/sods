'''The hex38 self-hosted image assembler seed artifact.'''

from __future__ import annotations

from sods.bootstrap.assembler38 import HEX38_ASSEMBLER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX38_ASSEMBLER_BINARY = assemble_hex11(HEX38_ASSEMBLER_HEX11)
HEX38_ASSEMBLER_SHA256 = sha256(HEX38_ASSEMBLER_BINARY)

HEX38_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex38-assembler',
  architecture='x86_64-linux',
  source_file='hex38-assembler.hex11',
  sha256=HEX38_ASSEMBLER_SHA256,
  description='Self-hosted hex-text image assembler',
  source=HEX38_ASSEMBLER_HEX11,
  format='hex11',
)
