'''The hex33 code generator seed artifact, written in the hex33 language.'''

from __future__ import annotations

from sods.bootstrap.codegen33 import HEX33_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX33_CODEGEN_BINARY = assemble_hex11(HEX33_CODEGEN_HEX11)
HEX33_CODEGEN_SHA256 = sha256(HEX33_CODEGEN_BINARY)

HEX33_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex33-codegen',
  architecture='x86_64-linux',
  source_file='hex33-codegen.hex11',
  sha256=HEX33_CODEGEN_SHA256,
  description='Self-hosted generator with a heap and pointer arithmetic',
  source=HEX33_CODEGEN_HEX11,
  format='hex11',
)
