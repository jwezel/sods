'''The hex39 code generator seed artifact, written in the hex39 language.'''

from __future__ import annotations

from sods.bootstrap.codegen39 import HEX39_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX39_CODEGEN_BINARY = assemble_hex11(HEX39_CODEGEN_HEX11)
HEX39_CODEGEN_SHA256 = sha256(HEX39_CODEGEN_BINARY)

HEX39_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex39-codegen',
  architecture='x86_64-linux',
  source_file='hex39-codegen.hex11',
  sha256=HEX39_CODEGEN_SHA256,
  description='Self-hosted generator with the compiled standard library',
  source=HEX39_CODEGEN_HEX11,
  format='hex11',
)
