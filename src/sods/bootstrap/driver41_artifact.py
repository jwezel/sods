'''The hex41 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver41 import HEX41_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX41_DRIVER_BINARY = assemble_hex11(HEX41_DRIVER_HEX11)
HEX41_DRIVER_SHA256 = sha256(HEX41_DRIVER_BINARY)

HEX41_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex41-driver',
  architecture='x86_64-linux',
  source_file='hex41-driver.hex11',
  sha256=HEX41_DRIVER_SHA256,
  description='Self-hosted source-to-binary driver with includes and structs',
  source=HEX41_DRIVER_HEX11,
  format='hex11',
)
