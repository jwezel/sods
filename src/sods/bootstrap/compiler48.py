'''The hex48 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex48_compiler import HEX48_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX48_COMPILER_BINARY = assemble_hex11(HEX48_COMPILER_HEX11)
HEX48_COMPILER_SHA256 = sha256(HEX48_COMPILER_BINARY)

HEX48_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex48-compiler',
  architecture='x86_64-linux',
  source_file='hex48-compiler.hex11',
  sha256=HEX48_COMPILER_SHA256,
  description='Hex48 compiler with typed globals and static/extern linkage',
  source=HEX48_COMPILER_HEX11,
  format='hex11',
)
