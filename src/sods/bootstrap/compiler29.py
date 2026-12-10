'''The hex29 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex29_compiler import HEX29_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX29_COMPILER_BINARY = assemble_hex11(HEX29_COMPILER_HEX11)
HEX29_COMPILER_SHA256 = sha256(HEX29_COMPILER_BINARY)

HEX29_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex29-compiler',
  architecture='x86_64-linux',
  source_file='hex29-compiler.hex11',
  sha256=HEX29_COMPILER_SHA256,
  description='Hex29 compiler with integer division and modulo, in hex11',
  source=HEX29_COMPILER_HEX11,
  format='hex11',
)
