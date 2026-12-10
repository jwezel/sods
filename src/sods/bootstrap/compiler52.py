'''The hex52 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex52_compiler import HEX52_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX52_COMPILER_BINARY = assemble_hex11(HEX52_COMPILER_HEX11)
HEX52_COMPILER_SHA256 = sha256(HEX52_COMPILER_BINARY)

HEX52_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex52-compiler',
  architecture='x86_64-linux',
  source_file='hex52-compiler.hex11',
  sha256=HEX52_COMPILER_SHA256,
  description='Hex52 compiler with variadic functions and va_arg',
  source=HEX52_COMPILER_HEX11,
  format='hex11',
)
