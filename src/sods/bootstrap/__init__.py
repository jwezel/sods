'''Bootstrap seed values and the stage0/stage1 artifacts.'''

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex0 import assemble_hex0
from sods.bootstrap.hex1 import assemble_hex1
from sods.bootstrap.hex2 import assemble_hex2
from sods.bootstrap.hex3 import assemble_hex3
from sods.bootstrap.hex4 import assemble_hex4
from sods.bootstrap.hex5 import assemble_hex5
from sods.bootstrap.hex6 import assemble_hex6
from sods.bootstrap.hex7 import assemble_hex7
from sods.bootstrap.hex8 import assemble_hex8
from sods.bootstrap.hex10 import assemble_hex10
from sods.bootstrap.hex11 import assemble_hex11, link_hex11
from sods.bootstrap.hex9 import assemble_hex9
from sods.bootstrap.assembler import (
  HEX1_ASSEMBLER_ARTIFACT,
  HEX1_ASSEMBLER_BINARY,
  HEX1_ASSEMBLER_HEX0,
  HEX1_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler2 import (
  HEX2_ASSEMBLER_ARTIFACT,
  HEX2_ASSEMBLER_BINARY,
  HEX2_ASSEMBLER_HEX1,
  HEX2_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler3 import (
  HEX3_ASSEMBLER_ARTIFACT,
  HEX3_ASSEMBLER_BINARY,
  HEX3_ASSEMBLER_HEX2,
  HEX3_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler4 import (
  HEX4_ASSEMBLER_ARTIFACT,
  HEX4_ASSEMBLER_BINARY,
  HEX4_ASSEMBLER_HEX3,
  HEX4_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler5 import (
  HEX5_ASSEMBLER_ARTIFACT,
  HEX5_ASSEMBLER_BINARY,
  HEX5_ASSEMBLER_HEX4,
  HEX5_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler6 import (
  HEX6_ASSEMBLER_ARTIFACT,
  HEX6_ASSEMBLER_BINARY,
  HEX6_ASSEMBLER_HEX5,
  HEX6_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler7 import (
  HEX7_ASSEMBLER_ARTIFACT,
  HEX7_ASSEMBLER_BINARY,
  HEX7_ASSEMBLER_HEX6,
  HEX7_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler8 import (
  HEX8_ASSEMBLER_ARTIFACT,
  HEX8_ASSEMBLER_BINARY,
  HEX8_ASSEMBLER_HEX7,
  HEX8_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler9 import (
  HEX9_ASSEMBLER_ARTIFACT,
  HEX9_ASSEMBLER_BINARY,
  HEX9_ASSEMBLER_HEX8,
  HEX9_ASSEMBLER_SHA256,
)
from sods.bootstrap.assembler10 import (
  HEX10_ASSEMBLER_ARTIFACT,
  HEX10_ASSEMBLER_BINARY,
  HEX10_ASSEMBLER_HEX9,
  HEX10_ASSEMBLER_SHA256,
)
from sods.bootstrap.compiler13 import (
  HEX13_COMPILER_ARTIFACT,
  HEX13_COMPILER_BINARY,
  HEX13_COMPILER_HEX11,
  HEX13_COMPILER_SHA256,
)
from sods.bootstrap.compiler12 import (
  HEX12_COMPILER_ARTIFACT,
  HEX12_COMPILER_BINARY,
  HEX12_COMPILER_HEX11,
  HEX12_COMPILER_SHA256,
)
from sods.bootstrap.assembler11 import (
  HEX11_ASSEMBLER_ARTIFACT,
  HEX11_ASSEMBLER_BINARY,
  HEX11_ASSEMBLER_HEX10,
  HEX11_ASSEMBLER_SHA256,
)
from sods.bootstrap.linker11 import (
  HEX11_LINKER_ARTIFACT,
  HEX11_LINKER_BINARY,
  HEX11_LINKER_HEX10,
  HEX11_LINKER_SHA256,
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
from sods.bootstrap.stage2 import (
  STAGE2_ARTIFACT,
  STAGE2_BINARY,
  STAGE2_SHA256,
  STAGE2_SOURCE,
  stage2_binary,
)
from sods.bootstrap.stage3 import (
  STAGE3_ARTIFACT,
  STAGE3_BINARY,
  STAGE3_SHA256,
  STAGE3_SOURCE,
  stage3_binary,
)
from sods.bootstrap.stage4 import (
  STAGE4_ARTIFACT,
  STAGE4_BINARY,
  STAGE4_SHA256,
  STAGE4_SOURCE,
  stage4_binary,
)
from sods.bootstrap.stage5 import (
  STAGE5_ARTIFACT,
  STAGE5_BINARY,
  STAGE5_SHA256,
  STAGE5_SOURCE,
  stage5_binary,
)
from sods.bootstrap.stage6 import (
  STAGE6_ARTIFACT,
  STAGE6_BINARY,
  STAGE6_SHA256,
  STAGE6_SOURCE,
  stage6_binary,
)
from sods.bootstrap.stage7 import (
  STAGE7_ARTIFACT,
  STAGE7_BINARY,
  STAGE7_SHA256,
  STAGE7_SOURCE,
  stage7_binary,
)
from sods.bootstrap.stage8 import (
  STAGE8_ARTIFACT,
  STAGE8_BINARY,
  STAGE8_SHA256,
  STAGE8_SOURCE,
  stage8_binary,
)
from sods.bootstrap.stage9 import (
  STAGE9_ARTIFACT,
  STAGE9_BINARY,
  STAGE9_SHA256,
  STAGE9_SOURCE,
  stage9_binary,
)
from sods.bootstrap.stage10 import (
  STAGE10_ARTIFACT,
  STAGE10_BINARY,
  STAGE10_SHA256,
  STAGE10_SOURCE,
  stage10_binary,
)
from sods.bootstrap.stage11 import (
  STAGE11_ARTIFACT,
  STAGE11_BINARY,
  STAGE11_SHA256,
  STAGE11_SOURCE,
  stage11_binary,
)
from sods.bootstrap.stage12 import (
  PROGRAM_SOURCE as STAGE12_PROGRAM_SOURCE,
  STAGE12_ARTIFACT,
  STAGE12_BINARY,
  STAGE12_SHA256,
  STAGE12_SOURCE,
)
from sods.bootstrap.stage13 import (
  PROGRAM_SOURCE as STAGE13_PROGRAM_SOURCE,
  STAGE13_ARTIFACT,
  STAGE13_BINARY,
  STAGE13_SHA256,
  STAGE13_SOURCE,
)

SEED = BootstrapSeed(
  1,
  (
    STAGE0_ARTIFACT,
    STAGE1_ARTIFACT,
    HEX1_ASSEMBLER_ARTIFACT,
    HEX2_ASSEMBLER_ARTIFACT,
    STAGE2_ARTIFACT,
    HEX3_ASSEMBLER_ARTIFACT,
    STAGE3_ARTIFACT,
    HEX4_ASSEMBLER_ARTIFACT,
    STAGE4_ARTIFACT,
    HEX5_ASSEMBLER_ARTIFACT,
    STAGE5_ARTIFACT,
    HEX6_ASSEMBLER_ARTIFACT,
    STAGE6_ARTIFACT,
    HEX7_ASSEMBLER_ARTIFACT,
    STAGE7_ARTIFACT,
    HEX8_ASSEMBLER_ARTIFACT,
    STAGE8_ARTIFACT,
    HEX9_ASSEMBLER_ARTIFACT,
    STAGE9_ARTIFACT,
    HEX10_ASSEMBLER_ARTIFACT,
    STAGE10_ARTIFACT,
    HEX11_ASSEMBLER_ARTIFACT,
    HEX11_LINKER_ARTIFACT,
    STAGE11_ARTIFACT,
    HEX12_COMPILER_ARTIFACT,
    STAGE12_ARTIFACT,
    HEX13_COMPILER_ARTIFACT,
    STAGE13_ARTIFACT,
  ),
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
  'HEX2_ASSEMBLER_ARTIFACT',
  'HEX2_ASSEMBLER_BINARY',
  'HEX2_ASSEMBLER_HEX1',
  'HEX2_ASSEMBLER_SHA256',
  'HEX3_ASSEMBLER_ARTIFACT',
  'HEX3_ASSEMBLER_BINARY',
  'HEX3_ASSEMBLER_HEX2',
  'HEX3_ASSEMBLER_SHA256',
  'HEX4_ASSEMBLER_ARTIFACT',
  'HEX4_ASSEMBLER_BINARY',
  'HEX4_ASSEMBLER_HEX3',
  'HEX4_ASSEMBLER_SHA256',
  'HEX5_ASSEMBLER_ARTIFACT',
  'HEX5_ASSEMBLER_BINARY',
  'HEX5_ASSEMBLER_HEX4',
  'HEX5_ASSEMBLER_SHA256',
  'HEX6_ASSEMBLER_ARTIFACT',
  'HEX6_ASSEMBLER_BINARY',
  'HEX6_ASSEMBLER_HEX5',
  'HEX6_ASSEMBLER_SHA256',
  'HEX7_ASSEMBLER_ARTIFACT',
  'HEX7_ASSEMBLER_BINARY',
  'HEX7_ASSEMBLER_HEX6',
  'HEX7_ASSEMBLER_SHA256',
  'HEX8_ASSEMBLER_ARTIFACT',
  'HEX8_ASSEMBLER_BINARY',
  'HEX8_ASSEMBLER_HEX7',
  'HEX8_ASSEMBLER_SHA256',
  'HEX9_ASSEMBLER_ARTIFACT',
  'HEX9_ASSEMBLER_BINARY',
  'HEX9_ASSEMBLER_HEX8',
  'HEX9_ASSEMBLER_SHA256',
  'HEX10_ASSEMBLER_ARTIFACT',
  'HEX10_ASSEMBLER_BINARY',
  'HEX10_ASSEMBLER_HEX9',
  'HEX10_ASSEMBLER_SHA256',
  'HEX11_ASSEMBLER_ARTIFACT',
  'HEX11_ASSEMBLER_BINARY',
  'HEX11_ASSEMBLER_HEX10',
  'HEX11_ASSEMBLER_SHA256',
  'HEX11_LINKER_ARTIFACT',
  'HEX11_LINKER_BINARY',
  'HEX11_LINKER_HEX10',
  'HEX11_LINKER_SHA256',
  'HEX12_COMPILER_ARTIFACT',
  'HEX12_COMPILER_BINARY',
  'HEX12_COMPILER_HEX11',
  'HEX12_COMPILER_SHA256',
  'HEX13_COMPILER_ARTIFACT',
  'HEX13_COMPILER_BINARY',
  'HEX13_COMPILER_HEX11',
  'HEX13_COMPILER_SHA256',
  'SEED',
  'STAGE0_ARTIFACT',
  'STAGE1_ARTIFACT',
  'STAGE1_BINARY',
  'STAGE1_SHA256',
  'STAGE1_SOURCE',
  'STAGE2_ARTIFACT',
  'STAGE2_BINARY',
  'STAGE2_SHA256',
  'STAGE2_SOURCE',
  'STAGE3_ARTIFACT',
  'STAGE3_BINARY',
  'STAGE3_SHA256',
  'STAGE3_SOURCE',
  'STAGE4_ARTIFACT',
  'STAGE4_BINARY',
  'STAGE4_SHA256',
  'STAGE4_SOURCE',
  'STAGE5_ARTIFACT',
  'STAGE5_BINARY',
  'STAGE5_SHA256',
  'STAGE5_SOURCE',
  'STAGE6_ARTIFACT',
  'STAGE6_BINARY',
  'STAGE6_SHA256',
  'STAGE6_SOURCE',
  'STAGE7_ARTIFACT',
  'STAGE7_BINARY',
  'STAGE7_SHA256',
  'STAGE7_SOURCE',
  'STAGE8_ARTIFACT',
  'STAGE8_BINARY',
  'STAGE8_SHA256',
  'STAGE8_SOURCE',
  'STAGE9_ARTIFACT',
  'STAGE9_BINARY',
  'STAGE9_SHA256',
  'STAGE9_SOURCE',
  'STAGE10_ARTIFACT',
  'STAGE10_BINARY',
  'STAGE10_SHA256',
  'STAGE10_SOURCE',
  'STAGE11_ARTIFACT',
  'STAGE11_BINARY',
  'STAGE11_SHA256',
  'STAGE11_SOURCE',
  'STAGE12_ARTIFACT',
  'STAGE12_BINARY',
  'STAGE12_PROGRAM_SOURCE',
  'STAGE12_SHA256',
  'STAGE12_SOURCE',
  'STAGE13_ARTIFACT',
  'STAGE13_BINARY',
  'STAGE13_PROGRAM_SOURCE',
  'STAGE13_SHA256',
  'STAGE13_SOURCE',
  'assemble_artifact',
  'assemble_hex0',
  'assemble_hex1',
  'assemble_hex2',
  'assemble_hex3',
  'assemble_hex4',
  'assemble_hex5',
  'assemble_hex6',
  'assemble_hex7',
  'assemble_hex8',
  'assemble_hex9',
  'assemble_hex10',
  'assemble_hex11',
  'link_hex11',
  'load_seed',
  'stage0_binary',
  'stage1_binary',
  'stage2_binary',
  'stage3_binary',
  'stage4_binary',
  'stage5_binary',
  'stage6_binary',
  'stage7_binary',
  'stage8_binary',
  'stage9_binary',
  'stage10_binary',
  'stage11_binary',
  'verify_seed',
  'write_seed',
]
