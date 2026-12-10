'''The hex45 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex45_compiler import HEX45_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX45_COMPILER_BINARY = assemble_hex11(HEX45_COMPILER_HEX11)
HEX45_COMPILER_SHA256 = sha256(HEX45_COMPILER_BINARY)

HEX45_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex45-compiler',
  architecture='x86_64-linux',
  source_file='hex45-compiler.hex11',
  sha256=HEX45_COMPILER_SHA256,
  description='Hex45 compiler with goto, labels, and sizeof',
  source=HEX45_COMPILER_HEX11,
  format='hex11',
)
