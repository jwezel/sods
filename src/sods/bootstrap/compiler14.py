'''The hex14 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex14_compiler import HEX14_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX14_COMPILER_BINARY = assemble_hex11(HEX14_COMPILER_HEX11)
HEX14_COMPILER_SHA256 = sha256(HEX14_COMPILER_BINARY)

HEX14_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex14-compiler',
  architecture='x86_64-linux',
  source_file='hex14-compiler.hex11',
  sha256=HEX14_COMPILER_SHA256,
  description='Hex14 compiler with functions and stack frames, written in hex11',
  source=HEX14_COMPILER_HEX11,
  format='hex11',
)
