'''The hex49 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver49 import HEX49_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX49_DRIVER_BINARY = assemble_hex11(HEX49_DRIVER_HEX11)
HEX49_DRIVER_SHA256 = sha256(HEX49_DRIVER_BINARY)

HEX49_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex49-driver',
  architecture='x86_64-linux',
  source_file='hex49-driver.hex11',
  sha256=HEX49_DRIVER_SHA256,
  description='Self-hosted driver with fixed arrays and const globals',
  source=HEX49_DRIVER_HEX11,
  format='hex11',
)
