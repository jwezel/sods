'''The hex43 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver43 import HEX43_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX43_DRIVER_BINARY = assemble_hex11(HEX43_DRIVER_HEX11)
HEX43_DRIVER_SHA256 = sha256(HEX43_DRIVER_BINARY)

HEX43_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex43-driver',
  architecture='x86_64-linux',
  source_file='hex43-driver.hex11',
  sha256=HEX43_DRIVER_SHA256,
  description='Self-hosted driver with continue, do/while, enums, and unions',
  source=HEX43_DRIVER_HEX11,
  format='hex11',
)
