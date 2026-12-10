'''The hex47 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex47_compiler import HEX47_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX47_COMPILER_BINARY = assemble_hex11(HEX47_COMPILER_HEX11)
HEX47_COMPILER_SHA256 = sha256(HEX47_COMPILER_BINARY)

HEX47_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex47-compiler',
  architecture='x86_64-linux',
  source_file='hex47-compiler.hex11',
  sha256=HEX47_COMPILER_SHA256,
  description='Hex47 compiler with sized integers and casts',
  source=HEX47_COMPILER_HEX11,
  format='hex11',
)
