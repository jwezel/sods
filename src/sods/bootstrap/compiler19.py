'''The hex19 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex19_compiler import HEX19_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX19_COMPILER_BINARY = assemble_hex11(HEX19_COMPILER_HEX11)
HEX19_COMPILER_SHA256 = sha256(HEX19_COMPILER_BINARY)

HEX19_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex19-compiler',
  architecture='x86_64-linux',
  source_file='hex19-compiler.hex11',
  sha256=HEX19_COMPILER_SHA256,
  description='Hex19 compiler with a bump allocator, written in hex11',
  source=HEX19_COMPILER_HEX11,
  format='hex11',
)
