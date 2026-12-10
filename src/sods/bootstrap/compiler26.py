'''The hex26 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex26_compiler import HEX26_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX26_COMPILER_BINARY = assemble_hex11(HEX26_COMPILER_HEX11)
HEX26_COMPILER_SHA256 = sha256(HEX26_COMPILER_BINARY)

HEX26_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex26-compiler',
  architecture='x86_64-linux',
  source_file='hex26-compiler.hex11',
  sha256=HEX26_COMPILER_SHA256,
  description='Hex26 compiler with global mutable state, in hex11',
  source=HEX26_COMPILER_HEX11,
  format='hex11',
)
