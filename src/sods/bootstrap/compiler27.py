'''The hex27 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex27_compiler import HEX27_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX27_COMPILER_BINARY = assemble_hex11(HEX27_COMPILER_HEX11)
HEX27_COMPILER_SHA256 = sha256(HEX27_COMPILER_BINARY)

HEX27_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex27-compiler',
  architecture='x86_64-linux',
  source_file='hex27-compiler.hex11',
  sha256=HEX27_COMPILER_SHA256,
  description='Hex27 compiler with a read builtin, written in hex11',
  source=HEX27_COMPILER_HEX11,
  format='hex11',
)
