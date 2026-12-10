'''The hex13 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex13_compiler import HEX13_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX13_COMPILER_BINARY = assemble_hex11(HEX13_COMPILER_HEX11)
HEX13_COMPILER_SHA256 = sha256(HEX13_COMPILER_BINARY)

HEX13_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex13-compiler',
  architecture='x86_64-linux',
  source_file='hex13-compiler.hex11',
  sha256=HEX13_COMPILER_SHA256,
  description='Hex13 compiler with comparisons and if/while, written in hex11',
  source=HEX13_COMPILER_HEX11,
  format='hex11',
)
