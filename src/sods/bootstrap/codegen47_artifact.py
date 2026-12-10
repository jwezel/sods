'''The hex47 code generator seed artifact, written in the hex47 language.'''

from __future__ import annotations

from sods.bootstrap.codegen47 import HEX47_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX47_CODEGEN_BINARY = assemble_hex11(HEX47_CODEGEN_HEX11)
HEX47_CODEGEN_SHA256 = sha256(HEX47_CODEGEN_BINARY)

HEX47_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex47-codegen',
  architecture='x86_64-linux',
  source_file='hex47-codegen.hex11',
  sha256=HEX47_CODEGEN_SHA256,
  description='Self-hosted generator with sized integers and casts',
  source=HEX47_CODEGEN_HEX11,
  format='hex11',
)
