'''The hex11 linker seed artifact, written in hex10.'''

from __future__ import annotations

from sods.bootstrap.hex10 import assemble_hex10
from sods.bootstrap.hex11_linker import HEX11_LINKER_HEX10
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX11_LINKER_BINARY = assemble_hex10(HEX11_LINKER_HEX10)
HEX11_LINKER_SHA256 = sha256(HEX11_LINKER_BINARY)

HEX11_LINKER_ARTIFACT = BootstrapArtifact(
  name='hex11-linker',
  architecture='x86_64-linux',
  source_file='hex11-linker.hex10',
  sha256=HEX11_LINKER_SHA256,
  description='Hex11 object linker, written in hex10',
  source=HEX11_LINKER_HEX10,
  format='hex10',
)
