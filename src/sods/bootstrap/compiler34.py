'''The hex34 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex34_compiler import HEX34_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX34_COMPILER_BINARY = assemble_hex11(HEX34_COMPILER_HEX11)
HEX34_COMPILER_SHA256 = sha256(HEX34_COMPILER_BINARY)

HEX34_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex34-compiler',
  architecture='x86_64-linux',
  source_file='hex34-compiler.hex11',
  sha256=HEX34_COMPILER_SHA256,
  description='Hex34 compiler sized for self-hosted struct support',
  source=HEX34_COMPILER_HEX11,
  format='hex11',
)
