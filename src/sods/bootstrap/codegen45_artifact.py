'''The hex45 code generator seed artifact, written in the hex45 language.'''

from __future__ import annotations

from sods.bootstrap.codegen45 import HEX45_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX45_CODEGEN_BINARY = assemble_hex11(HEX45_CODEGEN_HEX11)
HEX45_CODEGEN_SHA256 = sha256(HEX45_CODEGEN_BINARY)

HEX45_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex45-codegen',
  architecture='x86_64-linux',
  source_file='hex45-codegen.hex11',
  sha256=HEX45_CODEGEN_SHA256,
  description='Self-hosted generator with goto, labels, and sizeof',
  source=HEX45_CODEGEN_HEX11,
  format='hex11',
)
