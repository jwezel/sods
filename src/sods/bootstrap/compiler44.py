'''The hex44 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex44_compiler import HEX44_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX44_COMPILER_BINARY = assemble_hex11(HEX44_COMPILER_HEX11)
HEX44_COMPILER_SHA256 = sha256(HEX44_COMPILER_BINARY)

HEX44_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex44-compiler',
  architecture='x86_64-linux',
  source_file='hex44-compiler.hex11',
  sha256=HEX44_COMPILER_SHA256,
  description='Hex44 compiler with bitwise operators and typedef',
  source=HEX44_COMPILER_HEX11,
  format='hex11',
)
