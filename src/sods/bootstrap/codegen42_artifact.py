'''The hex42 code generator seed artifact, written in the hex42 language.'''

from __future__ import annotations

from sods.bootstrap.codegen42 import HEX42_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX42_CODEGEN_BINARY = assemble_hex11(HEX42_CODEGEN_HEX11)
HEX42_CODEGEN_SHA256 = sha256(HEX42_CODEGEN_BINARY)

HEX42_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex42-codegen',
  architecture='x86_64-linux',
  source_file='hex42-codegen.hex11',
  sha256=HEX42_CODEGEN_SHA256,
  description='Self-hosted generator with typed structs and for/switch',
  source=HEX42_CODEGEN_HEX11,
  format='hex11',
)
