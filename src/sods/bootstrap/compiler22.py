'''The hex22 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex22_compiler import HEX22_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX22_COMPILER_BINARY = assemble_hex11(HEX22_COMPILER_HEX11)
HEX22_COMPILER_SHA256 = sha256(HEX22_COMPILER_BINARY)

HEX22_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex22-compiler',
  architecture='x86_64-linux',
  source_file='hex22-compiler.hex11',
  sha256=HEX22_COMPILER_SHA256,
  description='Hex22 compiler with function pointers, written in hex11',
  source=HEX22_COMPILER_HEX11,
  format='hex11',
)
