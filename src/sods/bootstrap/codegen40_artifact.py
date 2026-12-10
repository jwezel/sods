'''The hex40 code generator seed artifact, written in the hex40 language.'''

from __future__ import annotations

from sods.bootstrap.codegen40 import HEX40_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX40_CODEGEN_BINARY = assemble_hex11(HEX40_CODEGEN_HEX11)
HEX40_CODEGEN_SHA256 = sha256(HEX40_CODEGEN_BINARY)

HEX40_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex40-codegen',
  architecture='x86_64-linux',
  source_file='hex40-codegen.hex11',
  sha256=HEX40_CODEGEN_SHA256,
  description='Self-hosted generator with logical, unary, and function pointers',
  source=HEX40_CODEGEN_HEX11,
  format='hex11',
)
