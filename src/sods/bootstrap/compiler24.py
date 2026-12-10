'''The hex24 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex24_compiler import HEX24_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX24_COMPILER_BINARY = assemble_hex11(HEX24_COMPILER_HEX11)
HEX24_COMPILER_SHA256 = sha256(HEX24_COMPILER_BINARY)

HEX24_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex24-compiler',
  architecture='x86_64-linux',
  source_file='hex24-compiler.hex11',
  sha256=HEX24_COMPILER_SHA256,
  description='Hex24 compiler with printf-style formatting, in hex11',
  source=HEX24_COMPILER_HEX11,
  format='hex11',
)
