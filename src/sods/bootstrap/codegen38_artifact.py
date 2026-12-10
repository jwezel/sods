'''The hex38 code generator seed artifact, written in the hex38 language.'''

from __future__ import annotations

from sods.bootstrap.codegen38 import HEX38_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX38_CODEGEN_BINARY = assemble_hex11(HEX38_CODEGEN_HEX11)
HEX38_CODEGEN_SHA256 = sha256(HEX38_CODEGEN_BINARY)

HEX38_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex38-codegen',
  architecture='x86_64-linux',
  source_file='hex38-codegen.hex11',
  sha256=HEX38_CODEGEN_SHA256,
  description='Self-hosted generator with the write builtin',
  source=HEX38_CODEGEN_HEX11,
  format='hex11',
)
