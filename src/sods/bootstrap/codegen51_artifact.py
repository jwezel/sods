'''The hex51 code generator seed artifact, written in the hex51 language.'''

from __future__ import annotations

from sods.bootstrap.codegen51 import HEX51_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX51_CODEGEN_BINARY = assemble_hex11(HEX51_CODEGEN_HEX11)
HEX51_CODEGEN_SHA256 = sha256(HEX51_CODEGEN_BINARY)

HEX51_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex51-codegen',
  architecture='x86_64-linux',
  source_file='hex51-codegen.hex11',
  sha256=HEX51_CODEGEN_SHA256,
  description='Self-hosted generator with scalar pointers and dereference',
  source=HEX51_CODEGEN_HEX11,
  format='hex11',
)
