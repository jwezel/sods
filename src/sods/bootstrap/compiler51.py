'''The hex51 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex51_compiler import HEX51_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX51_COMPILER_BINARY = assemble_hex11(HEX51_COMPILER_HEX11)
HEX51_COMPILER_SHA256 = sha256(HEX51_COMPILER_BINARY)

HEX51_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex51-compiler',
  architecture='x86_64-linux',
  source_file='hex51-compiler.hex11',
  sha256=HEX51_COMPILER_SHA256,
  description='Hex51 compiler with scalar pointers and dereference',
  source=HEX51_COMPILER_HEX11,
  format='hex11',
)
