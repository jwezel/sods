'''The hex43 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex43_compiler import HEX43_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX43_COMPILER_BINARY = assemble_hex11(HEX43_COMPILER_HEX11)
HEX43_COMPILER_SHA256 = sha256(HEX43_COMPILER_BINARY)

HEX43_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex43-compiler',
  architecture='x86_64-linux',
  source_file='hex43-compiler.hex11',
  sha256=HEX43_COMPILER_SHA256,
  description='Hex43 compiler with continue, do/while, enums, and unions',
  source=HEX43_COMPILER_HEX11,
  format='hex11',
)
