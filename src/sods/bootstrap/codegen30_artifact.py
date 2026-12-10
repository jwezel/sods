'''The hex30 code generator seed artifact, written in the hex30 language.'''

from __future__ import annotations

from sods.bootstrap.codegen30 import HEX30_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX30_CODEGEN_BINARY = assemble_hex11(HEX30_CODEGEN_HEX11)
HEX30_CODEGEN_SHA256 = sha256(HEX30_CODEGEN_BINARY)

HEX30_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex30-codegen',
  architecture='x86_64-linux',
  source_file='hex30-codegen.hex11',
  sha256=HEX30_CODEGEN_SHA256,
  description='Self-hosted generator for functions, frames, and calls',
  source=HEX30_CODEGEN_HEX11,
  format='hex11',
)
