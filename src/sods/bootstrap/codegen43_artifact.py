'''The hex43 code generator seed artifact, written in the hex43 language.'''

from __future__ import annotations

from sods.bootstrap.codegen43 import HEX43_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX43_CODEGEN_BINARY = assemble_hex11(HEX43_CODEGEN_HEX11)
HEX43_CODEGEN_SHA256 = sha256(HEX43_CODEGEN_BINARY)

HEX43_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex43-codegen',
  architecture='x86_64-linux',
  source_file='hex43-codegen.hex11',
  sha256=HEX43_CODEGEN_SHA256,
  description='Self-hosted generator with continue, do/while, enums, and unions',
  source=HEX43_CODEGEN_HEX11,
  format='hex11',
)
