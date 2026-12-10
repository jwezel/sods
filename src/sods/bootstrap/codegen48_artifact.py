'''The hex48 code generator seed artifact, written in the hex48 language.'''

from __future__ import annotations

from sods.bootstrap.codegen48 import HEX48_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX48_CODEGEN_BINARY = assemble_hex11(HEX48_CODEGEN_HEX11)
HEX48_CODEGEN_SHA256 = sha256(HEX48_CODEGEN_BINARY)

HEX48_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex48-codegen',
  architecture='x86_64-linux',
  source_file='hex48-codegen.hex11',
  sha256=HEX48_CODEGEN_SHA256,
  description='Self-hosted generator with typed globals and static/extern',
  source=HEX48_CODEGEN_HEX11,
  format='hex11',
)
