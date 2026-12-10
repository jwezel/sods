'''The hex50 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver50 import HEX50_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX50_DRIVER_BINARY = assemble_hex11(HEX50_DRIVER_HEX11)
HEX50_DRIVER_SHA256 = sha256(HEX50_DRIVER_BINARY)

HEX50_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex50-driver',
  architecture='x86_64-linux',
  source_file='hex50-driver.hex11',
  sha256=HEX50_DRIVER_SHA256,
  description='Self-hosted driver with array initializers and 2D arrays',
  source=HEX50_DRIVER_HEX11,
  format='hex11',
)
