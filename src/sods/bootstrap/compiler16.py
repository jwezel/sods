'''The hex16 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex16_compiler import HEX16_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX16_COMPILER_BINARY = assemble_hex11(HEX16_COMPILER_HEX11)
HEX16_COMPILER_SHA256 = sha256(HEX16_COMPILER_BINARY)

HEX16_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex16-compiler',
  architecture='x86_64-linux',
  source_file='hex16-compiler.hex11',
  sha256=HEX16_COMPILER_SHA256,
  description='Hex16 compiler with typed pointers and word arrays, in hex11',
  source=HEX16_COMPILER_HEX11,
  format='hex11',
)
