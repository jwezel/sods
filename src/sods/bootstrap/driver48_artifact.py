'''The hex48 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver48 import HEX48_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX48_DRIVER_BINARY = assemble_hex11(HEX48_DRIVER_HEX11)
HEX48_DRIVER_SHA256 = sha256(HEX48_DRIVER_BINARY)

HEX48_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex48-driver',
  architecture='x86_64-linux',
  source_file='hex48-driver.hex11',
  sha256=HEX48_DRIVER_SHA256,
  description='Self-hosted driver with typed globals and static/extern',
  source=HEX48_DRIVER_HEX11,
  format='hex11',
)
