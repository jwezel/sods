'''The hex44 code generator seed artifact, written in the hex44 language.'''

from __future__ import annotations

from sods.bootstrap.codegen44 import HEX44_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX44_CODEGEN_BINARY = assemble_hex11(HEX44_CODEGEN_HEX11)
HEX44_CODEGEN_SHA256 = sha256(HEX44_CODEGEN_BINARY)

HEX44_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex44-codegen',
  architecture='x86_64-linux',
  source_file='hex44-codegen.hex11',
  sha256=HEX44_CODEGEN_SHA256,
  description='Self-hosted generator with bitwise operators and typedef',
  source=HEX44_CODEGEN_HEX11,
  format='hex11',
)
