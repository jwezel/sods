'''The hex44 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver44 import HEX44_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX44_DRIVER_BINARY = assemble_hex11(HEX44_DRIVER_HEX11)
HEX44_DRIVER_SHA256 = sha256(HEX44_DRIVER_BINARY)

HEX44_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex44-driver',
  architecture='x86_64-linux',
  source_file='hex44-driver.hex11',
  sha256=HEX44_DRIVER_SHA256,
  description='Self-hosted driver with bitwise operators and typedef',
  source=HEX44_DRIVER_HEX11,
  format='hex11',
)
