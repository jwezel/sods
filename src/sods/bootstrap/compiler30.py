'''The hex30 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex30_compiler import HEX30_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX30_COMPILER_BINARY = assemble_hex11(HEX30_COMPILER_HEX11)
HEX30_COMPILER_SHA256 = sha256(HEX30_COMPILER_BINARY)

HEX30_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex30-compiler',
  architecture='x86_64-linux',
  source_file='hex30-compiler.hex11',
  sha256=HEX30_COMPILER_SHA256,
  description='Hex30 compiler sized for self-hosted function codegen',
  source=HEX30_COMPILER_HEX11,
  format='hex11',
)
