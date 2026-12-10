'''The hex32 code generator seed artifact, written in the hex32 language.'''

from __future__ import annotations

from sods.bootstrap.codegen32 import HEX32_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX32_CODEGEN_BINARY = assemble_hex11(HEX32_CODEGEN_HEX11)
HEX32_CODEGEN_SHA256 = sha256(HEX32_CODEGEN_BINARY)

HEX32_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex32-codegen',
  architecture='x86_64-linux',
  source_file='hex32-codegen.hex11',
  sha256=HEX32_CODEGEN_SHA256,
  description='Self-hosted generator with strings, buffers, and indexing',
  source=HEX32_CODEGEN_HEX11,
  format='hex11',
)
