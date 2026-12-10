'''The hex52 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver52 import HEX52_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX52_DRIVER_BINARY = assemble_hex11(HEX52_DRIVER_HEX11)
HEX52_DRIVER_SHA256 = sha256(HEX52_DRIVER_BINARY)

HEX52_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex52-driver',
  architecture='x86_64-linux',
  source_file='hex52-driver.hex11',
  sha256=HEX52_DRIVER_SHA256,
  description='Self-hosted driver with variadic functions and va_arg',
  source=HEX52_DRIVER_HEX11,
  format='hex11',
)
