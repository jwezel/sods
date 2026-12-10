'''The hex49 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex49_compiler import HEX49_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX49_COMPILER_BINARY = assemble_hex11(HEX49_COMPILER_HEX11)
HEX49_COMPILER_SHA256 = sha256(HEX49_COMPILER_BINARY)

HEX49_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex49-compiler',
  architecture='x86_64-linux',
  source_file='hex49-compiler.hex11',
  sha256=HEX49_COMPILER_SHA256,
  description='Hex49 compiler with fixed arrays and const globals',
  source=HEX49_COMPILER_HEX11,
  format='hex11',
)
