'''The hex31 code generator seed artifact, written in the hex31 language.'''

from __future__ import annotations

from sods.bootstrap.codegen31 import HEX31_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX31_CODEGEN_BINARY = assemble_hex11(HEX31_CODEGEN_HEX11)
HEX31_CODEGEN_SHA256 = sha256(HEX31_CODEGEN_BINARY)

HEX31_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex31-codegen',
  architecture='x86_64-linux',
  source_file='hex31-codegen.hex11',
  sha256=HEX31_CODEGEN_SHA256,
  description='Self-hosted generator with comparisons, if/else, and while',
  source=HEX31_CODEGEN_HEX11,
  format='hex11',
)
