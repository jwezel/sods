'''The hex45 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver45 import HEX45_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX45_DRIVER_BINARY = assemble_hex11(HEX45_DRIVER_HEX11)
HEX45_DRIVER_SHA256 = sha256(HEX45_DRIVER_BINARY)

HEX45_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex45-driver',
  architecture='x86_64-linux',
  source_file='hex45-driver.hex11',
  sha256=HEX45_DRIVER_SHA256,
  description='Self-hosted driver with goto, labels, and sizeof',
  source=HEX45_DRIVER_HEX11,
  format='hex11',
)
