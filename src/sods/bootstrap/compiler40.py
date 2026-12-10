'''The hex40 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex40_compiler import HEX40_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX40_COMPILER_BINARY = assemble_hex11(HEX40_COMPILER_HEX11)
HEX40_COMPILER_SHA256 = sha256(HEX40_COMPILER_BINARY)

HEX40_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex40-compiler',
  architecture='x86_64-linux',
  source_file='hex40-compiler.hex11',
  sha256=HEX40_COMPILER_SHA256,
  description='Hex40 compiler with logical, unary, and function-pointer support',
  source=HEX40_COMPILER_HEX11,
  format='hex11',
)
