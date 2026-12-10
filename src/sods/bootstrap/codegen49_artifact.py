'''The hex49 code generator seed artifact, written in the hex49 language.'''

from __future__ import annotations

from sods.bootstrap.codegen49 import HEX49_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX49_CODEGEN_BINARY = assemble_hex11(HEX49_CODEGEN_HEX11)
HEX49_CODEGEN_SHA256 = sha256(HEX49_CODEGEN_BINARY)

HEX49_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex49-codegen',
  architecture='x86_64-linux',
  source_file='hex49-codegen.hex11',
  sha256=HEX49_CODEGEN_SHA256,
  description='Self-hosted generator with fixed arrays and const globals',
  source=HEX49_CODEGEN_HEX11,
  format='hex11',
)
