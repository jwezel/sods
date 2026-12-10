'''The hex37 code generator seed artifact, written in the hex37 language.'''

from __future__ import annotations

from sods.bootstrap.codegen37 import HEX37_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX37_CODEGEN_BINARY = assemble_hex11(HEX37_CODEGEN_HEX11)
HEX37_CODEGEN_SHA256 = sha256(HEX37_CODEGEN_BINARY)

HEX37_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex37-codegen',
  architecture='x86_64-linux',
  source_file='hex37-codegen.hex11',
  sha256=HEX37_CODEGEN_SHA256,
  description='Self-hosted generator with bytes, strlen, and read builtins',
  source=HEX37_CODEGEN_HEX11,
  format='hex11',
)
