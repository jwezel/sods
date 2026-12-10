'''The hex39 self-hosted driver seed artifact.'''

from __future__ import annotations

from sods.bootstrap.driver39 import HEX39_DRIVER_HEX11
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX39_DRIVER_BINARY = assemble_hex11(HEX39_DRIVER_HEX11)
HEX39_DRIVER_SHA256 = sha256(HEX39_DRIVER_BINARY)

HEX39_DRIVER_ARTIFACT = BootstrapArtifact(
  name='hex39-driver',
  architecture='x86_64-linux',
  source_file='hex39-driver.hex11',
  sha256=HEX39_DRIVER_SHA256,
  description='Self-hosted source-to-binary compiler driver',
  source=HEX39_DRIVER_HEX11,
  format='hex11',
)
