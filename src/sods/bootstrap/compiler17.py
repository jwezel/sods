'''The hex17 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex17_compiler import HEX17_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX17_COMPILER_BINARY = assemble_hex11(HEX17_COMPILER_HEX11)
HEX17_COMPILER_SHA256 = sha256(HEX17_COMPILER_BINARY)

HEX17_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex17-compiler',
  architecture='x86_64-linux',
  source_file='hex17-compiler.hex11',
  sha256=HEX17_COMPILER_SHA256,
  description='Hex17 compiler with typed signatures and structs, in hex11',
  source=HEX17_COMPILER_HEX11,
  format='hex11',
)
