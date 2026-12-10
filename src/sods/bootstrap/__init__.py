'''Bootstrap seed values and the stage0/stage1 artifacts.'''

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex0 import assemble_hex0
from sods.bootstrap.hex1 import assemble_hex1
from sods.bootstrap.assembler import (
  HEX1_ASSEMBLER_ARTIFACT,
  HEX1_ASSEMBLER_BINARY,
  HEX1_ASSEMBLER_HEX0,
  HEX1_ASSEMBLER_SHA256,
)
from sods.bootstrap.manifest import (
  BootstrapArtifact,
  BootstrapSeed,
  assemble_artifact,
  load_seed,
  verify_seed,
  write_seed,
)
from sods.bootstrap.stage0 import (
  EXIT42_HEX0,
  EXIT42_SHA256,
  STAGE0_ARTIFACT,
  stage0_binary,
)
from sods.bootstrap.stage1 import (
  STAGE1_ARTIFACT,
  STAGE1_BINARY,
  STAGE1_SHA256,
  STAGE1_SOURCE,
  stage1_binary,
)

SEED = BootstrapSeed(
  1,
  (STAGE0_ARTIFACT, STAGE1_ARTIFACT, HEX1_ASSEMBLER_ARTIFACT),
)

__all__ = [
  'BootstrapArtifact',
  'BootstrapError',
  'BootstrapSeed',
  'EXIT42_HEX0',
  'EXIT42_SHA256',
  'HEX1_ASSEMBLER_ARTIFACT',
  'HEX1_ASSEMBLER_BINARY',
  'HEX1_ASSEMBLER_HEX0',
  'HEX1_ASSEMBLER_SHA256',
  'SEED',
  'STAGE0_ARTIFACT',
  'STAGE1_ARTIFACT',
  'STAGE1_BINARY',
  'STAGE1_SHA256',
  'STAGE1_SOURCE',
  'assemble_artifact',
  'assemble_hex0',
  'assemble_hex1',
  'load_seed',
  'stage0_binary',
  'stage1_binary',
  'verify_seed',
  'write_seed',
]
