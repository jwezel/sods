'''The hex46 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver46 import HEX46_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX46_DRIVER_BINARY = assemble_hex11(HEX46_DRIVER_HEX11)
HEX46_DRIVER_SHA256 = sha256(HEX46_DRIVER_BINARY)

HEX46_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex46-driver',
  architecture='x86_64-linux',
  source_file='hex46-driver.hex11',
  sha256=HEX46_DRIVER_SHA256,
  description='Self-hosted driver with struct pointers and struct arrays',
  source=HEX46_DRIVER_HEX11,
  format='hex11',
)
