'''The hex46 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex46_compiler import HEX46_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX46_COMPILER_BINARY = assemble_hex11(HEX46_COMPILER_HEX11)
HEX46_COMPILER_SHA256 = sha256(HEX46_COMPILER_BINARY)

HEX46_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex46-compiler',
  architecture='x86_64-linux',
  source_file='hex46-compiler.hex11',
  sha256=HEX46_COMPILER_SHA256,
  description='Hex46 compiler with struct pointers and struct arrays',
  source=HEX46_COMPILER_HEX11,
  format='hex11',
)
