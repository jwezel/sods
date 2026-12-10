'''The hex15 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex15_compiler import HEX15_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX15_COMPILER_BINARY = assemble_hex11(HEX15_COMPILER_HEX11)
HEX15_COMPILER_SHA256 = sha256(HEX15_COMPILER_BINARY)

HEX15_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex15-compiler',
  architecture='x86_64-linux',
  source_file='hex15-compiler.hex11',
  sha256=HEX15_COMPILER_SHA256,
  description='Hex15 compiler with strings and byte indexing, written in hex11',
  source=HEX15_COMPILER_HEX11,
  format='hex11',
)
