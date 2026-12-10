'''The hex11 assembler seed artifact, written in hex10.'''

from __future__ import annotations

from sods.bootstrap.hex10 import assemble_hex10
from sods.bootstrap.hex11_assembler import HEX11_ASSEMBLER_HEX10
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX11_ASSEMBLER_BINARY = assemble_hex10(HEX11_ASSEMBLER_HEX10)
HEX11_ASSEMBLER_SHA256 = sha256(HEX11_ASSEMBLER_BINARY)

HEX11_ASSEMBLER_ARTIFACT = BootstrapArtifact(
  name='hex11-assembler',
  architecture='x86_64-linux',
  source_file='hex11-assembler.hex10',
  sha256=HEX11_ASSEMBLER_SHA256,
  description='Hex11 assembler and object emitter, written in hex10',
  source=HEX11_ASSEMBLER_HEX10,
  format='hex10',
)
