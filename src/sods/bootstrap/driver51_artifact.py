'''The hex51 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver51 import HEX51_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX51_DRIVER_BINARY = assemble_hex11(HEX51_DRIVER_HEX11)
HEX51_DRIVER_SHA256 = sha256(HEX51_DRIVER_BINARY)

HEX51_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex51-driver',
  architecture='x86_64-linux',
  source_file='hex51-driver.hex11',
  sha256=HEX51_DRIVER_SHA256,
  description='Self-hosted driver with scalar pointers and dereference',
  source=HEX51_DRIVER_HEX11,
  format='hex11',
)
