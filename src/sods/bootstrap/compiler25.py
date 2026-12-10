'''The hex25 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex25_compiler import HEX25_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX25_COMPILER_BINARY = assemble_hex11(HEX25_COMPILER_HEX11)
HEX25_COMPILER_SHA256 = sha256(HEX25_COMPILER_BINARY)

HEX25_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex25-compiler',
  architecture='x86_64-linux',
  source_file='hex25-compiler.hex11',
  sha256=HEX25_COMPILER_SHA256,
  description='Hex25 compiler with include composition and constants, in hex11',
  source=HEX25_COMPILER_HEX11,
  format='hex11',
)
