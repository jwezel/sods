'''The hex28 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex28_compiler import HEX28_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX28_COMPILER_BINARY = assemble_hex11(HEX28_COMPILER_HEX11)
HEX28_COMPILER_SHA256 = sha256(HEX28_COMPILER_BINARY)

HEX28_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex28-compiler',
  architecture='x86_64-linux',
  source_file='hex28-compiler.hex11',
  sha256=HEX28_COMPILER_SHA256,
  description='Hex28 compiler with prototypes and room for self-hosting',
  source=HEX28_COMPILER_HEX11,
  format='hex11',
)
