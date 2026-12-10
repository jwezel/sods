'''The hex12 compiler seed artifact, written in hex11.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex12_compiler import HEX12_COMPILER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX12_COMPILER_BINARY = assemble_hex11(HEX12_COMPILER_HEX11)
HEX12_COMPILER_SHA256 = sha256(HEX12_COMPILER_BINARY)

HEX12_COMPILER_ARTIFACT = BootstrapArtifact(
  name='hex12-compiler',
  architecture='x86_64-linux',
  source_file='hex12-compiler.hex11',
  sha256=HEX12_COMPILER_SHA256,
  description='Hex12 compiler for a small imperative language, written in hex11',
  source=HEX12_COMPILER_HEX11,
  format='hex11',
)
