'''The hex36 code generator seed artifact, written in the hex36 language.'''

from __future__ import annotations

from sods.bootstrap.codegen36 import HEX36_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX36_CODEGEN_BINARY = assemble_hex11(HEX36_CODEGEN_HEX11)
HEX36_CODEGEN_SHA256 = sha256(HEX36_CODEGEN_BINARY)

HEX36_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex36-codegen',
  architecture='x86_64-linux',
  source_file='hex36-codegen.hex11',
  sha256=HEX36_CODEGEN_SHA256,
  description='Self-hosted generator with forward declarations and large frames',
  source=HEX36_CODEGEN_HEX11,
  format='hex11',
)
