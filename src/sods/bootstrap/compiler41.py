'''The hex41 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex41_compiler import HEX41_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX41_COMPILER_BINARY = assemble_hex11(HEX41_COMPILER_HEX11)
HEX41_COMPILER_SHA256 = sha256(HEX41_COMPILER_BINARY)

HEX41_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex41-compiler',
  architecture='x86_64-linux',
  source_file='hex41-compiler.hex11',
  sha256=HEX41_COMPILER_SHA256,
  description='Hex41 compiler with file-reading support',
  source=HEX41_COMPILER_HEX11,
  format='hex11',
)
