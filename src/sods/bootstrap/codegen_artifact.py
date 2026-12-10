'''The hex29 code generator seed artifact, written in the hex29 language.'''

from __future__ import annotations

from sods.bootstrap.codegen29 import HEX29_CODEGEN_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX29_CODEGEN_BINARY = assemble_hex11(HEX29_CODEGEN_HEX11)
HEX29_CODEGEN_SHA256 = sha256(HEX29_CODEGEN_BINARY)

HEX29_CODEGEN_ARTIFACT = BootstrapArtifact(
  name='hex29-codegen',
  architecture='x86_64-linux',
  source_file='hex29-codegen.hex11',
  sha256=HEX29_CODEGEN_SHA256,
  description='Self-hosted code generator for expressions and statements',
  source=HEX29_CODEGEN_HEX11,
  format='hex11',
)
