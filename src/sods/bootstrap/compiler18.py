'''The hex18 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex18_compiler import HEX18_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX18_COMPILER_BINARY = assemble_hex11(HEX18_COMPILER_HEX11)
HEX18_COMPILER_SHA256 = sha256(HEX18_COMPILER_BINARY)

HEX18_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex18-compiler',
  architecture='x86_64-linux',
  source_file='hex18-compiler.hex11',
  sha256=HEX18_COMPILER_SHA256,
  description='Hex18 compiler with nested structs and struct arrays, in hex11',
  source=HEX18_COMPILER_HEX11,
  format='hex11',
)
