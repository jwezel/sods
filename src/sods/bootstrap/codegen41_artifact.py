'''The hex41 code generator seed artifact, written in the hex41 language.'''

from __future__ import annotations

from sods.bootstrap.codegen41 import HEX41_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX41_CODEGEN_BINARY = assemble_hex11(HEX41_CODEGEN_HEX11)
HEX41_CODEGEN_SHA256 = sha256(HEX41_CODEGEN_BINARY)

HEX41_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex41-codegen',
  architecture='x86_64-linux',
  source_file='hex41-codegen.hex11',
  sha256=HEX41_CODEGEN_SHA256,
  description='Self-hosted generator with includes and larger struct tables',
  source=HEX41_CODEGEN_HEX11,
  format='hex11',
)
