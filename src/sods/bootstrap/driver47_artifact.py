'''The hex47 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver47 import HEX47_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX47_DRIVER_BINARY = assemble_hex11(HEX47_DRIVER_HEX11)
HEX47_DRIVER_SHA256 = sha256(HEX47_DRIVER_BINARY)

HEX47_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex47-driver',
  architecture='x86_64-linux',
  source_file='hex47-driver.hex11',
  sha256=HEX47_DRIVER_SHA256,
  description='Self-hosted driver with sized integers and casts',
  source=HEX47_DRIVER_HEX11,
  format='hex11',
)
