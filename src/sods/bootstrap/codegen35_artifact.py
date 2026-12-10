'''The hex35 code generator seed artifact, written in the hex35 language.'''

from __future__ import annotations

from sods.bootstrap.codegen35 import HEX35_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX35_CODEGEN_BINARY = assemble_hex11(HEX35_CODEGEN_HEX11)
HEX35_CODEGEN_SHA256 = sha256(HEX35_CODEGEN_BINARY)

HEX35_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex35-codegen',
  architecture='x86_64-linux',
  source_file='hex35-codegen.hex11',
  sha256=HEX35_CODEGEN_SHA256,
  description='Self-hosted generator with constants, globals, and calls',
  source=HEX35_CODEGEN_HEX11,
  format='hex11',
)
