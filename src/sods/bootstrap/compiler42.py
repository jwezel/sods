'''The hex42 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex42_compiler import HEX42_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX42_COMPILER_BINARY = assemble_hex11(HEX42_COMPILER_HEX11)
HEX42_COMPILER_SHA256 = sha256(HEX42_COMPILER_BINARY)

HEX42_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex42-compiler',
  architecture='x86_64-linux',
  source_file='hex42-compiler.hex11',
  sha256=HEX42_COMPILER_SHA256,
  description='Hex42 compiler with for, switch, and break',
  source=HEX42_COMPILER_HEX11,
  format='hex11',
)
