'''The hex46 code generator seed artifact, written in the hex46 language.'''

from __future__ import annotations

from sods.bootstrap.codegen46 import HEX46_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX46_CODEGEN_BINARY = assemble_hex11(HEX46_CODEGEN_HEX11)
HEX46_CODEGEN_SHA256 = sha256(HEX46_CODEGEN_BINARY)

HEX46_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex46-codegen',
  architecture='x86_64-linux',
  source_file='hex46-codegen.hex11',
  sha256=HEX46_CODEGEN_SHA256,
  description='Self-hosted generator with struct pointers and struct arrays',
  source=HEX46_CODEGEN_HEX11,
  format='hex11',
)
