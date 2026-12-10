'''The hex34 code generator seed artifact, written in the hex34 language.'''

from __future__ import annotations

from sods.bootstrap.codegen34 import HEX34_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX34_CODEGEN_BINARY = assemble_hex11(HEX34_CODEGEN_HEX11)
HEX34_CODEGEN_SHA256 = sha256(HEX34_CODEGEN_BINARY)

HEX34_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex34-codegen',
  architecture='x86_64-linux',
  source_file='hex34-codegen.hex11',
  sha256=HEX34_CODEGEN_SHA256,
  description='Self-hosted generator with structs and field access',
  source=HEX34_CODEGEN_HEX11,
  format='hex11',
)
