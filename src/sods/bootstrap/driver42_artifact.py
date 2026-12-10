'''The hex42 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver42 import HEX42_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX42_DRIVER_BINARY = assemble_hex11(HEX42_DRIVER_HEX11)
HEX42_DRIVER_SHA256 = sha256(HEX42_DRIVER_BINARY)

HEX42_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex42-driver',
  architecture='x86_64-linux',
  source_file='hex42-driver.hex11',
  sha256=HEX42_DRIVER_SHA256,
  description='Self-hosted driver with typed structs and for/switch',
  source=HEX42_DRIVER_HEX11,
  format='hex11',
)
