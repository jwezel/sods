'''The hex40 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver40 import HEX40_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX40_DRIVER_BINARY = assemble_hex11(HEX40_DRIVER_HEX11)
HEX40_DRIVER_SHA256 = sha256(HEX40_DRIVER_BINARY)

HEX40_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex40-driver',
  architecture='x86_64-linux',
  source_file='hex40-driver.hex11',
  sha256=HEX40_DRIVER_SHA256,
  description='Self-hosted source-to-binary driver with the hex40 language',
  source=HEX40_DRIVER_HEX11,
  format='hex11',
)
