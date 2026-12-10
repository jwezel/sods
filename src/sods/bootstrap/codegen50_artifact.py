'''The hex50 code generator seed artifact, written in the hex50 language.'''

from __future__ import annotations

from sods.bootstrap.codegen50 import HEX50_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX50_CODEGEN_BINARY = assemble_hex11(HEX50_CODEGEN_HEX11)
HEX50_CODEGEN_SHA256 = sha256(HEX50_CODEGEN_BINARY)

HEX50_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex50-codegen',
  architecture='x86_64-linux',
  source_file='hex50-codegen.hex11',
  sha256=HEX50_CODEGEN_SHA256,
  description='Self-hosted generator with array initializers and 2D arrays',
  source=HEX50_CODEGEN_HEX11,
  format='hex11',
)
