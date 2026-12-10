'''The hex50 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex50_compiler import HEX50_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX50_COMPILER_BINARY = assemble_hex11(HEX50_COMPILER_HEX11)
HEX50_COMPILER_SHA256 = sha256(HEX50_COMPILER_BINARY)

HEX50_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex50-compiler',
  architecture='x86_64-linux',
  source_file='hex50-compiler.hex11',
  sha256=HEX50_COMPILER_SHA256,
  description='Hex50 compiler with array initializers and 2D arrays',
  source=HEX50_COMPILER_HEX11,
  format='hex11',
)
