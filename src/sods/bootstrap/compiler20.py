'''The hex20 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex20_compiler import HEX20_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX20_COMPILER_BINARY = assemble_hex11(HEX20_COMPILER_HEX11)
HEX20_COMPILER_SHA256 = sha256(HEX20_COMPILER_BINARY)

HEX20_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex20-compiler',
  architecture='x86_64-linux',
  source_file='hex20-compiler.hex11',
  sha256=HEX20_COMPILER_SHA256,
  description='Hex20 compiler with block scopes and a free list, in hex11',
  source=HEX20_COMPILER_HEX11,
  format='hex11',
)
