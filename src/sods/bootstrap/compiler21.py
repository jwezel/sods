'''The hex21 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex21_compiler import HEX21_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX21_COMPILER_BINARY = assemble_hex11(HEX21_COMPILER_HEX11)
HEX21_COMPILER_SHA256 = sha256(HEX21_COMPILER_BINARY)

HEX21_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex21-compiler',
  architecture='x86_64-linux',
  source_file='hex21-compiler.hex11',
  sha256=HEX21_COMPILER_SHA256,
  description='Hex21 compiler with split/coalesce heap and pointer equality',
  source=HEX21_COMPILER_HEX11,
  format='hex11',
)
