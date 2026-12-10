'''The hex23 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex23_compiler import HEX23_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX23_COMPILER_BINARY = assemble_hex11(HEX23_COMPILER_HEX11)
HEX23_COMPILER_SHA256 = sha256(HEX23_COMPILER_BINARY)

HEX23_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex23-compiler',
  architecture='x86_64-linux',
  source_file='hex23-compiler.hex11',
  sha256=HEX23_COMPILER_SHA256,
  description='Hex23 compiler with a built-in standard library, in hex11',
  source=HEX23_COMPILER_HEX11,
  format='hex11',
)
