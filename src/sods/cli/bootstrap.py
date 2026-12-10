'''``sods bootstrap``: stage0 seed manifest, verifier, and first step.'''

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from sods.bootstrap import (
  HEX1_ASSEMBLER_BINARY,
  HEX2_ASSEMBLER_BINARY,
  HEX2_ASSEMBLER_HEX1,
  HEX2_ASSEMBLER_SHA256,
  HEX3_ASSEMBLER_BINARY,
  HEX3_ASSEMBLER_HEX2,
  HEX3_ASSEMBLER_SHA256,
  HEX4_ASSEMBLER_BINARY,
  HEX4_ASSEMBLER_HEX3,
  HEX4_ASSEMBLER_SHA256,
  HEX5_ASSEMBLER_BINARY,
  HEX5_ASSEMBLER_HEX4,
  HEX5_ASSEMBLER_SHA256,
  HEX6_ASSEMBLER_BINARY,
  HEX6_ASSEMBLER_HEX5,
  HEX6_ASSEMBLER_SHA256,
  HEX7_ASSEMBLER_BINARY,
  HEX7_ASSEMBLER_HEX6,
  HEX7_ASSEMBLER_SHA256,
  HEX8_ASSEMBLER_BINARY,
  HEX8_ASSEMBLER_HEX7,
  HEX8_ASSEMBLER_SHA256,
  HEX9_ASSEMBLER_BINARY,
  HEX9_ASSEMBLER_HEX8,
  HEX9_ASSEMBLER_SHA256,
  HEX10_ASSEMBLER_BINARY,
  HEX10_ASSEMBLER_HEX9,
  HEX10_ASSEMBLER_SHA256,
  HEX11_ASSEMBLER_BINARY,
  HEX11_ASSEMBLER_HEX10,
  HEX11_ASSEMBLER_SHA256,
  HEX11_LINKER_BINARY,
  HEX11_LINKER_HEX10,
  HEX11_LINKER_SHA256,
  HEX12_COMPILER_BINARY,
  HEX12_COMPILER_HEX11,
  HEX12_COMPILER_SHA256,
  HEX13_COMPILER_BINARY,
  HEX13_COMPILER_HEX11,
  HEX13_COMPILER_SHA256,
  HEX14_COMPILER_BINARY,
  HEX14_COMPILER_HEX11,
  HEX14_COMPILER_SHA256,
  HEX15_COMPILER_BINARY,
  HEX15_COMPILER_HEX11,
  HEX15_COMPILER_SHA256,
  HEX16_COMPILER_BINARY,
  HEX16_COMPILER_HEX11,
  HEX16_COMPILER_SHA256,
  HEX17_COMPILER_BINARY,
  HEX17_COMPILER_HEX11,
  HEX17_COMPILER_SHA256,
  HEX18_COMPILER_BINARY,
  HEX18_COMPILER_HEX11,
  HEX18_COMPILER_SHA256,
  HEX19_COMPILER_BINARY,
  HEX19_COMPILER_HEX11,
  HEX19_COMPILER_SHA256,
  HEX20_COMPILER_BINARY,
  HEX20_COMPILER_HEX11,
  HEX20_COMPILER_SHA256,
  HEX21_COMPILER_BINARY,
  HEX21_COMPILER_HEX11,
  HEX21_COMPILER_SHA256,
  HEX22_COMPILER_BINARY,
  HEX22_COMPILER_HEX11,
  HEX22_COMPILER_SHA256,
  HEX23_COMPILER_BINARY,
  HEX23_COMPILER_HEX11,
  HEX23_COMPILER_SHA256,
  HEX24_COMPILER_BINARY,
  HEX24_COMPILER_HEX11,
  HEX24_COMPILER_SHA256,
  HEX25_COMPILER_BINARY,
  HEX25_COMPILER_HEX11,
  HEX25_COMPILER_SHA256,
  HEX26_COMPILER_BINARY,
  HEX26_COMPILER_HEX11,
  HEX26_COMPILER_SHA256,
  HEX27_COMPILER_BINARY,
  HEX27_COMPILER_HEX11,
  HEX27_COMPILER_SHA256,
  HEX27_TOKENIZER_BINARY,
  HEX27_TOKENIZER_HEX11,
  HEX27_TOKENIZER_SHA256,
  HEX28_COMPILER_BINARY,
  HEX28_COMPILER_HEX11,
  HEX28_COMPILER_SHA256,
  HEX28_PARSER_BINARY,
  HEX28_PARSER_HEX11,
  HEX28_PARSER_SHA256,
  HEX29_CODEGEN_BINARY,
  HEX29_CODEGEN_HEX11,
  HEX29_CODEGEN_SHA256,
  HEX29_COMPILER_BINARY,
  HEX29_COMPILER_HEX11,
  HEX29_COMPILER_SHA256,
  HEX30_CODEGEN_BINARY,
  HEX30_CODEGEN_HEX11,
  HEX30_CODEGEN_SHA256,
  HEX30_COMPILER_BINARY,
  HEX30_COMPILER_HEX11,
  HEX30_COMPILER_SHA256,
  HEX31_CODEGEN_BINARY,
  HEX31_CODEGEN_HEX11,
  HEX31_CODEGEN_SHA256,
  HEX32_CODEGEN_BINARY,
  HEX32_CODEGEN_HEX11,
  HEX32_CODEGEN_SHA256,
  HEX33_CODEGEN_BINARY,
  HEX33_CODEGEN_HEX11,
  HEX33_CODEGEN_SHA256,
  HEX34_CODEGEN_BINARY,
  HEX34_CODEGEN_HEX11,
  HEX34_CODEGEN_SHA256,
  HEX34_COMPILER_BINARY,
  HEX34_COMPILER_HEX11,
  HEX34_COMPILER_SHA256,
  HEX35_CODEGEN_BINARY,
  HEX35_CODEGEN_HEX11,
  HEX35_CODEGEN_SHA256,
  HEX36_CODEGEN_BINARY,
  HEX36_CODEGEN_HEX11,
  HEX36_CODEGEN_SHA256,
  HEX37_CODEGEN_BINARY,
  HEX37_CODEGEN_HEX11,
  HEX37_CODEGEN_SHA256,
  HEX38_CODEGEN_BINARY,
  HEX38_CODEGEN_HEX11,
  HEX38_CODEGEN_SHA256,
  HEX38_ASSEMBLER_BINARY,
  HEX38_ASSEMBLER_HEX11,
  HEX38_ASSEMBLER_SHA256,
  HEX39_CODEGEN_BINARY,
  HEX39_CODEGEN_HEX11,
  HEX39_CODEGEN_SHA256,
  HEX39_DRIVER_BINARY,
  HEX39_DRIVER_HEX11,
  HEX39_DRIVER_SHA256,
  HEX40_COMPILER_BINARY,
  HEX40_COMPILER_HEX11,
  HEX40_COMPILER_SHA256,
  HEX40_CODEGEN_BINARY,
  HEX40_CODEGEN_HEX11,
  HEX40_CODEGEN_SHA256,
  HEX40_DRIVER_BINARY,
  HEX40_DRIVER_HEX11,
  HEX40_DRIVER_SHA256,
  HEX41_COMPILER_BINARY,
  HEX41_COMPILER_HEX11,
  HEX41_COMPILER_SHA256,
  HEX41_CODEGEN_BINARY,
  HEX41_CODEGEN_HEX11,
  HEX41_CODEGEN_SHA256,
  HEX41_DRIVER_BINARY,
  HEX41_DRIVER_HEX11,
  HEX41_DRIVER_SHA256,
  HEX42_COMPILER_BINARY,
  HEX42_COMPILER_HEX11,
  HEX42_COMPILER_SHA256,
  HEX42_CODEGEN_BINARY,
  HEX42_CODEGEN_HEX11,
  HEX42_CODEGEN_SHA256,
  HEX42_DRIVER_BINARY,
  HEX42_DRIVER_HEX11,
  HEX42_DRIVER_SHA256,
  HEX43_COMPILER_BINARY,
  HEX43_COMPILER_HEX11,
  HEX43_COMPILER_SHA256,
  HEX43_CODEGEN_BINARY,
  HEX43_CODEGEN_HEX11,
  HEX43_CODEGEN_SHA256,
  HEX43_DRIVER_BINARY,
  HEX43_DRIVER_HEX11,
  HEX43_DRIVER_SHA256,
  HEX44_COMPILER_BINARY,
  HEX44_COMPILER_HEX11,
  HEX44_COMPILER_SHA256,
  HEX44_CODEGEN_BINARY,
  HEX44_CODEGEN_HEX11,
  HEX44_CODEGEN_SHA256,
  HEX44_DRIVER_BINARY,
  HEX44_DRIVER_HEX11,
  HEX44_DRIVER_SHA256,
  HEX45_COMPILER_BINARY,
  HEX45_COMPILER_HEX11,
  HEX45_COMPILER_SHA256,
  HEX45_CODEGEN_BINARY,
  HEX45_CODEGEN_HEX11,
  HEX45_CODEGEN_SHA256,
  HEX45_DRIVER_BINARY,
  HEX45_DRIVER_HEX11,
  HEX45_DRIVER_SHA256,
  HEX46_COMPILER_BINARY,
  HEX46_COMPILER_HEX11,
  HEX46_COMPILER_SHA256,
  HEX46_CODEGEN_BINARY,
  HEX46_CODEGEN_HEX11,
  HEX46_CODEGEN_SHA256,
  HEX46_DRIVER_BINARY,
  HEX46_DRIVER_HEX11,
  HEX46_DRIVER_SHA256,
  HEX47_COMPILER_BINARY,
  HEX47_COMPILER_HEX11,
  HEX47_COMPILER_SHA256,
  HEX47_CODEGEN_BINARY,
  HEX47_CODEGEN_HEX11,
  HEX47_CODEGEN_SHA256,
  HEX47_DRIVER_BINARY,
  HEX47_DRIVER_HEX11,
  HEX47_DRIVER_SHA256,
  HEX48_COMPILER_BINARY,
  HEX48_COMPILER_HEX11,
  HEX48_COMPILER_SHA256,
  HEX48_CODEGEN_BINARY,
  HEX48_CODEGEN_HEX11,
  HEX48_CODEGEN_SHA256,
  HEX48_DRIVER_BINARY,
  HEX48_DRIVER_HEX11,
  HEX48_DRIVER_SHA256,
  HEX49_COMPILER_BINARY,
  HEX49_COMPILER_HEX11,
  HEX49_COMPILER_SHA256,
  HEX49_CODEGEN_BINARY,
  HEX49_CODEGEN_HEX11,
  HEX49_CODEGEN_SHA256,
  HEX49_DRIVER_BINARY,
  HEX49_DRIVER_HEX11,
  HEX49_DRIVER_SHA256,
  HEX50_COMPILER_BINARY,
  HEX50_COMPILER_HEX11,
  HEX50_COMPILER_SHA256,
  HEX50_CODEGEN_BINARY,
  HEX50_CODEGEN_HEX11,
  HEX50_CODEGEN_SHA256,
  HEX50_DRIVER_BINARY,
  HEX50_DRIVER_HEX11,
  HEX50_DRIVER_SHA256,
  HEX51_COMPILER_BINARY,
  HEX51_COMPILER_HEX11,
  HEX51_COMPILER_SHA256,
  HEX51_CODEGEN_BINARY,
  HEX51_CODEGEN_HEX11,
  HEX51_CODEGEN_SHA256,
  HEX51_DRIVER_BINARY,
  HEX51_DRIVER_HEX11,
  HEX51_DRIVER_SHA256,
  HEX52_COMPILER_BINARY,
  HEX52_COMPILER_HEX11,
  HEX52_COMPILER_SHA256,
  HEX52_CODEGEN_BINARY,
  HEX52_CODEGEN_HEX11,
  HEX52_CODEGEN_SHA256,
  HEX52_DRIVER_BINARY,
  HEX52_DRIVER_HEX11,
  HEX52_DRIVER_SHA256,
  SEED,
  STAGE2_SHA256,
  STAGE2_SOURCE,
  STAGE3_SHA256,
  STAGE3_SOURCE,
  STAGE4_SHA256,
  STAGE4_SOURCE,
  STAGE5_SHA256,
  STAGE5_SOURCE,
  STAGE6_SHA256,
  STAGE6_SOURCE,
  STAGE7_SHA256,
  STAGE7_SOURCE,
  STAGE8_SHA256,
  STAGE8_SOURCE,
  STAGE9_SHA256,
  STAGE9_SOURCE,
  STAGE10_SHA256,
  STAGE10_SOURCE,
  STAGE11_SHA256,
  STAGE11_SOURCE,
  STAGE12_SHA256,
  STAGE12_SOURCE,
  STAGE13_SHA256,
  STAGE13_SOURCE,
  STAGE14_SHA256,
  STAGE14_SOURCE,
  STAGE15_SHA256,
  STAGE15_SOURCE,
  STAGE16_SHA256,
  STAGE16_SOURCE,
  STAGE17_SHA256,
  STAGE17_SOURCE,
  STAGE18_SHA256,
  STAGE18_SOURCE,
  STAGE19_SHA256,
  STAGE19_SOURCE,
  STAGE20_SHA256,
  STAGE20_SOURCE,
  STAGE21_SHA256,
  STAGE21_SOURCE,
  STAGE22_SHA256,
  STAGE22_SOURCE,
  STAGE23_SHA256,
  STAGE23_SOURCE,
  STAGE24_SHA256,
  STAGE24_SOURCE,
  STAGE25_SHA256,
  STAGE25_SOURCE,
  STAGE26_SHA256,
  STAGE26_SOURCE,
  stage0_binary,
  stage1_binary,
  verify_seed,
  write_seed,
)
from sods.core.errors import SodsError
from sods.core.hashing import sha256


def add_bootstrap_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``bootstrap`` command.'''
  bootstrap = subparsers.add_parser('bootstrap', help='stage0 seed tools')
  commands = bootstrap.add_subparsers(dest='bootstrap_command', required=True)

  commands.add_parser('list', help='list the built-in seed artifacts')

  seed = commands.add_parser('seed', help='write the seed manifest and artifacts')
  seed.add_argument('--output', required=True, metavar='DIR')

  verify = commands.add_parser('verify', help='verify a seed directory')
  verify.add_argument('--seed', required=True, metavar='DIR')

  stage0 = commands.add_parser('stage0', help='assemble and optionally run stage0')
  stage0.add_argument('--output', required=True, metavar='FILE')
  stage0.add_argument('--run', action='store_true')

  stage1 = commands.add_parser('stage1', help='assemble and optionally run stage1')
  stage1.add_argument('--output', required=True, metavar='FILE')
  stage1.add_argument('--run', action='store_true')

  assembler = commands.add_parser(
    'assembler', help='write the self-hosting hex1 assembler binary'
  )
  assembler.add_argument('--output', required=True, metavar='FILE')

  hex2_assembler = commands.add_parser(
    'hex2-assembler', help='build the hex2 assembler with the hex1 assembler'
  )
  hex2_assembler.add_argument('--output', required=True, metavar='FILE')

  hex2 = commands.add_parser(
    'hex2', help='assemble a hex2 source with the hex2 assembler'
  )
  hex2.add_argument('--source', required=True, metavar='FILE')
  hex2.add_argument('--output', required=True, metavar='FILE')

  stage2 = commands.add_parser(
    'stage2', help='build and optionally run stage2 with hex2'
  )
  stage2.add_argument('--output', required=True, metavar='FILE')
  stage2.add_argument('--run', action='store_true')

  hex3_assembler = commands.add_parser(
    'hex3-assembler', help='build the hex3 assembler with the hex2 assembler'
  )
  hex3_assembler.add_argument('--output', required=True, metavar='FILE')

  hex3 = commands.add_parser(
    'hex3', help='assemble a hex3 source with the hex3 assembler'
  )
  hex3.add_argument('--source', required=True, metavar='FILE')
  hex3.add_argument('--output', required=True, metavar='FILE')

  stage3 = commands.add_parser(
    'stage3', help='build and optionally run stage3 with hex3'
  )
  stage3.add_argument('--output', required=True, metavar='FILE')
  stage3.add_argument('--run', action='store_true')

  hex4_assembler = commands.add_parser(
    'hex4-assembler', help='build the hex4 assembler with the hex3 assembler'
  )
  hex4_assembler.add_argument('--output', required=True, metavar='FILE')

  hex4 = commands.add_parser(
    'hex4', help='assemble a hex4 source with the hex4 assembler'
  )
  hex4.add_argument('--source', required=True, metavar='FILE')
  hex4.add_argument('--output', required=True, metavar='FILE')

  stage4 = commands.add_parser(
    'stage4', help='build and optionally run stage4 with hex4'
  )
  stage4.add_argument('--output', required=True, metavar='FILE')
  stage4.add_argument('--run', action='store_true')

  hex5_assembler = commands.add_parser(
    'hex5-assembler', help='build the hex5 assembler with the hex4 assembler'
  )
  hex5_assembler.add_argument('--output', required=True, metavar='FILE')

  hex5 = commands.add_parser(
    'hex5', help='assemble a hex5 source with the hex5 assembler'
  )
  hex5.add_argument('--source', required=True, metavar='FILE')
  hex5.add_argument('--output', required=True, metavar='FILE')

  stage5 = commands.add_parser(
    'stage5', help='build and optionally run stage5 with hex5'
  )
  stage5.add_argument('--output', required=True, metavar='FILE')
  stage5.add_argument('--run', action='store_true')

  hex6_assembler = commands.add_parser(
    'hex6-assembler', help='build the hex6 assembler with the hex5 assembler'
  )
  hex6_assembler.add_argument('--output', required=True, metavar='FILE')

  hex6 = commands.add_parser(
    'hex6', help='assemble a hex6 source with the hex6 assembler'
  )
  hex6.add_argument('--source', required=True, metavar='FILE')
  hex6.add_argument('--output', required=True, metavar='FILE')

  stage6 = commands.add_parser(
    'stage6', help='build and optionally run stage6 with hex6'
  )
  stage6.add_argument('--output', required=True, metavar='FILE')
  stage6.add_argument('--run', action='store_true')

  hex7_assembler = commands.add_parser(
    'hex7-assembler', help='build the hex7 assembler with the hex6 assembler'
  )
  hex7_assembler.add_argument('--output', required=True, metavar='FILE')

  hex7 = commands.add_parser(
    'hex7', help='assemble a hex7 source with the hex7 assembler'
  )
  hex7.add_argument('--source', required=True, metavar='FILE')
  hex7.add_argument('--output', required=True, metavar='FILE')

  stage7 = commands.add_parser(
    'stage7', help='build and optionally run stage7 with hex7'
  )
  stage7.add_argument('--output', required=True, metavar='FILE')
  stage7.add_argument('--run', action='store_true')

  hex8_assembler = commands.add_parser(
    'hex8-assembler', help='build the hex8 assembler with the hex7 assembler'
  )
  hex8_assembler.add_argument('--output', required=True, metavar='FILE')

  hex8 = commands.add_parser(
    'hex8', help='assemble a hex8 source with the hex8 assembler'
  )
  hex8.add_argument('--source', required=True, metavar='FILE')
  hex8.add_argument('--output', required=True, metavar='FILE')

  stage8 = commands.add_parser(
    'stage8', help='build and optionally run stage8 with hex8'
  )
  stage8.add_argument('--output', required=True, metavar='FILE')
  stage8.add_argument('--run', action='store_true')

  hex9_assembler = commands.add_parser(
    'hex9-assembler', help='build the hex9 assembler with the hex8 assembler'
  )
  hex9_assembler.add_argument('--output', required=True, metavar='FILE')

  hex9 = commands.add_parser(
    'hex9', help='assemble a hex9 source with the hex9 assembler'
  )
  hex9.add_argument('--source', required=True, metavar='FILE')
  hex9.add_argument('--output', required=True, metavar='FILE')

  stage9 = commands.add_parser(
    'stage9', help='build and optionally run stage9 with hex9'
  )
  stage9.add_argument('--output', required=True, metavar='FILE')
  stage9.add_argument('--run', action='store_true')

  hex10_assembler = commands.add_parser(
    'hex10-assembler', help='build the hex10 assembler with the hex9 assembler'
  )
  hex10_assembler.add_argument('--output', required=True, metavar='FILE')

  hex10 = commands.add_parser(
    'hex10', help='assemble a hex10 source with the hex10 assembler'
  )
  hex10.add_argument('--source', required=True, metavar='FILE')
  hex10.add_argument('--output', required=True, metavar='FILE')

  stage10 = commands.add_parser(
    'stage10', help='build and optionally run stage10 with hex10'
  )
  stage10.add_argument('--output', required=True, metavar='FILE')
  stage10.add_argument('--run', action='store_true')

  hex11_assembler = commands.add_parser(
    'hex11-assembler', help='build the hex11 assembler with the hex10 assembler'
  )
  hex11_assembler.add_argument('--output', required=True, metavar='FILE')

  hex11 = commands.add_parser(
    'hex11', help='assemble a hex11 source with the hex11 assembler'
  )
  hex11.add_argument('--source', required=True, metavar='FILE')
  hex11.add_argument('--output', required=True, metavar='FILE')

  linker = commands.add_parser(
    'linker', help='build the hex11 linker with the hex10 assembler'
  )
  linker.add_argument('--output', required=True, metavar='FILE')

  link = commands.add_parser('link', help='link hex11 object files')
  link.add_argument('--object', action='append', required=True, metavar='FILE')
  link.add_argument('--output', required=True, metavar='FILE')

  stage11 = commands.add_parser(
    'stage11', help='build and optionally run stage11 with hex11'
  )
  stage11.add_argument('--output', required=True, metavar='FILE')
  stage11.add_argument('--run', action='store_true')

  hex12_compiler = commands.add_parser(
    'hex12-compiler', help='build the hex12 compiler with the hex11 assembler'
  )
  hex12_compiler.add_argument('--output', required=True, metavar='FILE')

  hex12 = commands.add_parser(
    'hex12', help='compile a hex12 language source to hex11 text'
  )
  hex12.add_argument('--source', required=True, metavar='FILE')
  hex12.add_argument('--output', required=True, metavar='FILE')

  compile_command = commands.add_parser(
    'compile', help='compile a hex12 language source to an executable'
  )
  compile_command.add_argument('--source', required=True, metavar='FILE')
  compile_command.add_argument('--output', required=True, metavar='FILE')

  stage12 = commands.add_parser(
    'stage12', help='build and optionally run the compiler-produced stage12'
  )
  stage12.add_argument('--output', required=True, metavar='FILE')
  stage12.add_argument('--run', action='store_true')

  hex13_compiler = commands.add_parser(
    'hex13-compiler', help='build the hex13 compiler with the hex11 assembler'
  )
  hex13_compiler.add_argument('--output', required=True, metavar='FILE')

  hex13 = commands.add_parser(
    'hex13', help='compile a hex13 language source to hex11 text'
  )
  hex13.add_argument('--source', required=True, metavar='FILE')
  hex13.add_argument('--output', required=True, metavar='FILE')

  stage13 = commands.add_parser(
    'stage13', help='build and optionally run the compiler-produced stage13'
  )
  stage13.add_argument('--output', required=True, metavar='FILE')
  stage13.add_argument('--run', action='store_true')

  hex14_compiler = commands.add_parser(
    'hex14-compiler', help='build the hex14 compiler with the hex11 assembler'
  )
  hex14_compiler.add_argument('--output', required=True, metavar='FILE')

  hex14 = commands.add_parser(
    'hex14', help='compile a hex14 language source to hex11 text'
  )
  hex14.add_argument('--source', required=True, metavar='FILE')
  hex14.add_argument('--output', required=True, metavar='FILE')

  stage14 = commands.add_parser(
    'stage14', help='build and optionally run the compiler-produced stage14'
  )
  stage14.add_argument('--output', required=True, metavar='FILE')
  stage14.add_argument('--run', action='store_true')

  hex15_compiler = commands.add_parser(
    'hex15-compiler', help='build the hex15 compiler with the hex11 assembler'
  )
  hex15_compiler.add_argument('--output', required=True, metavar='FILE')

  hex15 = commands.add_parser(
    'hex15', help='compile a hex15 language source to hex11 text'
  )
  hex15.add_argument('--source', required=True, metavar='FILE')
  hex15.add_argument('--output', required=True, metavar='FILE')

  stage15 = commands.add_parser(
    'stage15', help='build and optionally run the compiler-produced stage15'
  )
  stage15.add_argument('--output', required=True, metavar='FILE')
  stage15.add_argument('--run', action='store_true')

  hex16_compiler = commands.add_parser(
    'hex16-compiler', help='build the hex16 compiler with the hex11 assembler'
  )
  hex16_compiler.add_argument('--output', required=True, metavar='FILE')

  hex16 = commands.add_parser(
    'hex16', help='compile a hex16 language source to hex11 text'
  )
  hex16.add_argument('--source', required=True, metavar='FILE')
  hex16.add_argument('--output', required=True, metavar='FILE')

  stage16 = commands.add_parser(
    'stage16', help='build and optionally run the compiler-produced stage16'
  )
  stage16.add_argument('--output', required=True, metavar='FILE')
  stage16.add_argument('--run', action='store_true')

  hex17_compiler = commands.add_parser(
    'hex17-compiler', help='build the hex17 compiler with the hex11 assembler'
  )
  hex17_compiler.add_argument('--output', required=True, metavar='FILE')

  hex17 = commands.add_parser(
    'hex17', help='compile a hex17 language source to hex11 text'
  )
  hex17.add_argument('--source', required=True, metavar='FILE')
  hex17.add_argument('--output', required=True, metavar='FILE')

  stage17 = commands.add_parser(
    'stage17', help='build and optionally run the compiler-produced stage17'
  )
  stage17.add_argument('--output', required=True, metavar='FILE')
  stage17.add_argument('--run', action='store_true')

  hex18_compiler = commands.add_parser(
    'hex18-compiler', help='build the hex18 compiler with the hex11 assembler'
  )
  hex18_compiler.add_argument('--output', required=True, metavar='FILE')

  hex18 = commands.add_parser(
    'hex18', help='compile a hex18 language source to hex11 text'
  )
  hex18.add_argument('--source', required=True, metavar='FILE')
  hex18.add_argument('--output', required=True, metavar='FILE')

  stage18 = commands.add_parser(
    'stage18', help='build and optionally run the compiler-produced stage18'
  )
  stage18.add_argument('--output', required=True, metavar='FILE')
  stage18.add_argument('--run', action='store_true')

  hex19_compiler = commands.add_parser(
    'hex19-compiler', help='build the hex19 compiler with the hex11 assembler'
  )
  hex19_compiler.add_argument('--output', required=True, metavar='FILE')

  hex19 = commands.add_parser(
    'hex19', help='compile a hex19 language source to hex11 text'
  )
  hex19.add_argument('--source', required=True, metavar='FILE')
  hex19.add_argument('--output', required=True, metavar='FILE')

  stage19 = commands.add_parser(
    'stage19', help='build and optionally run the compiler-produced stage19'
  )
  stage19.add_argument('--output', required=True, metavar='FILE')
  stage19.add_argument('--run', action='store_true')

  hex20_compiler = commands.add_parser(
    'hex20-compiler', help='build the hex20 compiler with the hex11 assembler'
  )
  hex20_compiler.add_argument('--output', required=True, metavar='FILE')

  hex20 = commands.add_parser(
    'hex20', help='compile a hex20 language source to hex11 text'
  )
  hex20.add_argument('--source', required=True, metavar='FILE')
  hex20.add_argument('--output', required=True, metavar='FILE')

  stage20 = commands.add_parser(
    'stage20', help='build and optionally run the compiler-produced stage20'
  )
  stage20.add_argument('--output', required=True, metavar='FILE')
  stage20.add_argument('--run', action='store_true')

  hex21_compiler = commands.add_parser(
    'hex21-compiler', help='build the hex21 compiler with the hex11 assembler'
  )
  hex21_compiler.add_argument('--output', required=True, metavar='FILE')

  hex21 = commands.add_parser(
    'hex21', help='compile a hex21 language source to hex11 text'
  )
  hex21.add_argument('--source', required=True, metavar='FILE')
  hex21.add_argument('--output', required=True, metavar='FILE')

  stage21 = commands.add_parser(
    'stage21', help='build and optionally run the compiler-produced stage21'
  )
  stage21.add_argument('--output', required=True, metavar='FILE')
  stage21.add_argument('--run', action='store_true')

  hex22_compiler = commands.add_parser(
    'hex22-compiler', help='build the hex22 compiler with the hex11 assembler'
  )
  hex22_compiler.add_argument('--output', required=True, metavar='FILE')

  hex22 = commands.add_parser(
    'hex22', help='compile a hex22 language source to hex11 text'
  )
  hex22.add_argument('--source', required=True, metavar='FILE')
  hex22.add_argument('--output', required=True, metavar='FILE')

  stage22 = commands.add_parser(
    'stage22', help='build and optionally run the compiler-produced stage22'
  )
  stage22.add_argument('--output', required=True, metavar='FILE')
  stage22.add_argument('--run', action='store_true')

  hex23_compiler = commands.add_parser(
    'hex23-compiler', help='build the hex23 compiler with the hex11 assembler'
  )
  hex23_compiler.add_argument('--output', required=True, metavar='FILE')

  hex23 = commands.add_parser(
    'hex23', help='compile a hex23 language source to hex11 text'
  )
  hex23.add_argument('--source', required=True, metavar='FILE')
  hex23.add_argument('--output', required=True, metavar='FILE')

  stage23 = commands.add_parser(
    'stage23', help='build and optionally run the compiler-produced stage23'
  )
  stage23.add_argument('--output', required=True, metavar='FILE')
  stage23.add_argument('--run', action='store_true')

  hex24_compiler = commands.add_parser(
    'hex24-compiler', help='build the hex24 compiler with the hex11 assembler'
  )
  hex24_compiler.add_argument('--output', required=True, metavar='FILE')

  hex24 = commands.add_parser(
    'hex24', help='compile a hex24 language source to hex11 text'
  )
  hex24.add_argument('--source', required=True, metavar='FILE')
  hex24.add_argument('--output', required=True, metavar='FILE')

  stage24 = commands.add_parser(
    'stage24', help='build and optionally run the compiler-produced stage24'
  )
  stage24.add_argument('--output', required=True, metavar='FILE')
  stage24.add_argument('--run', action='store_true')

  hex25_compiler = commands.add_parser(
    'hex25-compiler', help='build the hex25 compiler with the hex11 assembler'
  )
  hex25_compiler.add_argument('--output', required=True, metavar='FILE')

  hex25 = commands.add_parser(
    'hex25', help='compile a hex25 language source to hex11 text'
  )
  hex25.add_argument('--source', required=True, metavar='FILE')
  hex25.add_argument('--output', required=True, metavar='FILE')

  stage25 = commands.add_parser(
    'stage25', help='build and optionally run the compiler-produced stage25'
  )
  stage25.add_argument('--output', required=True, metavar='FILE')
  stage25.add_argument('--run', action='store_true')

  hex26_compiler = commands.add_parser(
    'hex26-compiler', help='build the hex26 compiler with the hex11 assembler'
  )
  hex26_compiler.add_argument('--output', required=True, metavar='FILE')

  hex26 = commands.add_parser(
    'hex26', help='compile a hex26 language source to hex11 text'
  )
  hex26.add_argument('--source', required=True, metavar='FILE')
  hex26.add_argument('--output', required=True, metavar='FILE')

  stage26 = commands.add_parser(
    'stage26', help='build and optionally run the compiler-produced stage26'
  )
  stage26.add_argument('--output', required=True, metavar='FILE')
  stage26.add_argument('--run', action='store_true')

  hex27_compiler = commands.add_parser(
    'hex27-compiler', help='build the hex27 compiler with the hex11 assembler'
  )
  hex27_compiler.add_argument('--output', required=True, metavar='FILE')

  hex27 = commands.add_parser(
    'hex27', help='compile a hex27 language source to hex11 text'
  )
  hex27.add_argument('--source', required=True, metavar='FILE')
  hex27.add_argument('--output', required=True, metavar='FILE')

  tokenizer = commands.add_parser(
    'tokenizer', help='build the self-hosted hex27 tokenizer'
  )
  tokenizer.add_argument('--output', required=True, metavar='FILE')

  hex28_compiler = commands.add_parser(
    'hex28-compiler', help='build the hex28 compiler with the hex11 assembler'
  )
  hex28_compiler.add_argument('--output', required=True, metavar='FILE')

  hex28 = commands.add_parser(
    'hex28', help='compile a hex28 language source to hex11 text'
  )
  hex28.add_argument('--source', required=True, metavar='FILE')
  hex28.add_argument('--output', required=True, metavar='FILE')

  parser = commands.add_parser('parser', help='build the self-hosted hex28 AST parser')
  parser.add_argument('--output', required=True, metavar='FILE')

  hex29_compiler = commands.add_parser(
    'hex29-compiler', help='build the hex29 compiler with the hex11 assembler'
  )
  hex29_compiler.add_argument('--output', required=True, metavar='FILE')

  hex29 = commands.add_parser(
    'hex29', help='compile a hex29 language source to hex11 text'
  )
  hex29.add_argument('--source', required=True, metavar='FILE')
  hex29.add_argument('--output', required=True, metavar='FILE')

  codegen = commands.add_parser(
    'codegen', help='build the self-hosted hex52 code generator'
  )
  codegen.add_argument('--output', required=True, metavar='FILE')

  hex30_compiler = commands.add_parser(
    'hex30-compiler', help='build the hex30 compiler with the hex11 assembler'
  )
  hex30_compiler.add_argument('--output', required=True, metavar='FILE')

  hex30 = commands.add_parser(
    'hex30', help='compile a hex30 language source to hex11 text'
  )
  hex30.add_argument('--source', required=True, metavar='FILE')
  hex30.add_argument('--output', required=True, metavar='FILE')

  hex34_compiler = commands.add_parser(
    'hex34-compiler', help='build the hex34 compiler with the hex11 assembler'
  )
  hex34_compiler.add_argument('--output', required=True, metavar='FILE')

  hex34 = commands.add_parser(
    'hex34', help='compile a hex34 language source to hex11 text'
  )
  hex34.add_argument('--source', required=True, metavar='FILE')
  hex34.add_argument('--output', required=True, metavar='FILE')

  hex38_assembler = commands.add_parser(
    'hex38-assembler',
    help='build the self-hosted hex38 image assembler',
  )
  hex38_assembler.add_argument('--output', required=True, metavar='FILE')

  hex40_compiler = commands.add_parser(
    'hex40-compiler', help='build the hex40 compiler with the hex11 assembler'
  )
  hex40_compiler.add_argument('--output', required=True, metavar='FILE')

  hex40 = commands.add_parser(
    'hex40', help='compile a hex40 language source to hex11 text'
  )
  hex40.add_argument('--source', required=True, metavar='FILE')
  hex40.add_argument('--output', required=True, metavar='FILE')

  hex41_compiler = commands.add_parser(
    'hex41-compiler', help='build the hex41 compiler with the hex11 assembler'
  )
  hex41_compiler.add_argument('--output', required=True, metavar='FILE')

  hex41 = commands.add_parser(
    'hex41', help='compile a hex41 language source to hex11 text'
  )
  hex41.add_argument('--source', required=True, metavar='FILE')
  hex41.add_argument('--output', required=True, metavar='FILE')

  hex42_compiler = commands.add_parser(
    'hex42-compiler', help='build the hex42 compiler with the hex11 assembler'
  )
  hex42_compiler.add_argument('--output', required=True, metavar='FILE')

  hex42 = commands.add_parser(
    'hex42', help='compile a hex42 language source to hex11 text'
  )
  hex42.add_argument('--source', required=True, metavar='FILE')
  hex42.add_argument('--output', required=True, metavar='FILE')

  hex43_compiler = commands.add_parser(
    'hex43-compiler', help='build the hex43 compiler with the hex11 assembler'
  )
  hex43_compiler.add_argument('--output', required=True, metavar='FILE')

  hex43 = commands.add_parser(
    'hex43', help='compile a hex43 language source to hex11 text'
  )
  hex43.add_argument('--source', required=True, metavar='FILE')
  hex43.add_argument('--output', required=True, metavar='FILE')

  hex44_compiler = commands.add_parser(
    'hex44-compiler', help='build the hex44 compiler with the hex11 assembler'
  )
  hex44_compiler.add_argument('--output', required=True, metavar='FILE')

  hex44 = commands.add_parser(
    'hex44', help='compile a hex44 language source to hex11 text'
  )
  hex44.add_argument('--source', required=True, metavar='FILE')
  hex44.add_argument('--output', required=True, metavar='FILE')

  hex45_compiler = commands.add_parser(
    'hex45-compiler', help='build the hex45 compiler with the hex11 assembler'
  )
  hex45_compiler.add_argument('--output', required=True, metavar='FILE')

  hex45 = commands.add_parser(
    'hex45', help='compile a hex45 language source to hex11 text'
  )
  hex45.add_argument('--source', required=True, metavar='FILE')
  hex45.add_argument('--output', required=True, metavar='FILE')

  hex46_compiler = commands.add_parser(
    'hex46-compiler', help='build the hex46 compiler with the hex11 assembler'
  )
  hex46_compiler.add_argument('--output', required=True, metavar='FILE')

  hex46 = commands.add_parser(
    'hex46', help='compile a hex46 language source to hex11 text'
  )
  hex46.add_argument('--source', required=True, metavar='FILE')
  hex46.add_argument('--output', required=True, metavar='FILE')

  hex47_compiler = commands.add_parser(
    'hex47-compiler', help='build the hex47 compiler with the hex11 assembler'
  )
  hex47_compiler.add_argument('--output', required=True, metavar='FILE')

  hex47 = commands.add_parser(
    'hex47', help='compile a hex47 language source to hex11 text'
  )
  hex47.add_argument('--source', required=True, metavar='FILE')
  hex47.add_argument('--output', required=True, metavar='FILE')

  hex48_compiler = commands.add_parser(
    'hex48-compiler', help='build the hex48 compiler with the hex11 assembler'
  )
  hex48_compiler.add_argument('--output', required=True, metavar='FILE')

  hex48 = commands.add_parser(
    'hex48', help='compile a hex48 language source to hex11 text'
  )
  hex48.add_argument('--source', required=True, metavar='FILE')
  hex48.add_argument('--output', required=True, metavar='FILE')

  hex49_compiler = commands.add_parser(
    'hex49-compiler', help='build the hex49 compiler with the hex11 assembler'
  )
  hex49_compiler.add_argument('--output', required=True, metavar='FILE')

  hex49 = commands.add_parser(
    'hex49', help='compile a hex49 language source to hex11 text'
  )
  hex49.add_argument('--source', required=True, metavar='FILE')
  hex49.add_argument('--output', required=True, metavar='FILE')

  hex50_compiler = commands.add_parser(
    'hex50-compiler', help='build the hex50 compiler with the hex11 assembler'
  )
  hex50_compiler.add_argument('--output', required=True, metavar='FILE')

  hex50 = commands.add_parser(
    'hex50', help='compile a hex50 language source to hex11 text'
  )
  hex50.add_argument('--source', required=True, metavar='FILE')
  hex50.add_argument('--output', required=True, metavar='FILE')

  hex51_compiler = commands.add_parser(
    'hex51-compiler', help='build the hex51 compiler with the hex11 assembler'
  )
  hex51_compiler.add_argument('--output', required=True, metavar='FILE')

  hex51 = commands.add_parser(
    'hex51', help='compile a hex51 language source to hex11 text'
  )
  hex51.add_argument('--source', required=True, metavar='FILE')
  hex51.add_argument('--output', required=True, metavar='FILE')

  hex52_compiler = commands.add_parser(
    'hex52-compiler', help='build the hex52 compiler with the hex11 assembler'
  )
  hex52_compiler.add_argument('--output', required=True, metavar='FILE')

  hex52 = commands.add_parser(
    'hex52', help='compile a hex52 language source to hex11 text'
  )
  hex52.add_argument('--source', required=True, metavar='FILE')
  hex52.add_argument('--output', required=True, metavar='FILE')

  hex39_driver = commands.add_parser(
    'hex39-driver',
    help='build the self-hosted hex39 source-to-binary driver',
  )
  hex39_driver.add_argument('--output', required=True, metavar='FILE')

  hex40_driver = commands.add_parser(
    'hex40-driver',
    help='build the self-hosted hex40 source-to-binary driver',
  )
  hex40_driver.add_argument('--output', required=True, metavar='FILE')

  hex41_driver = commands.add_parser(
    'hex41-driver',
    help='build the self-hosted hex41 source-to-binary driver',
  )
  hex41_driver.add_argument('--output', required=True, metavar='FILE')

  hex42_driver = commands.add_parser(
    'hex42-driver',
    help='build the self-hosted hex42 source-to-binary driver',
  )
  hex42_driver.add_argument('--output', required=True, metavar='FILE')

  hex43_driver = commands.add_parser(
    'hex43-driver',
    help='build the self-hosted hex43 source-to-binary driver',
  )
  hex43_driver.add_argument('--output', required=True, metavar='FILE')

  hex44_driver = commands.add_parser(
    'hex44-driver',
    help='build the self-hosted hex44 source-to-binary driver',
  )
  hex44_driver.add_argument('--output', required=True, metavar='FILE')

  hex45_driver = commands.add_parser(
    'hex45-driver',
    help='build the self-hosted hex45 source-to-binary driver',
  )
  hex45_driver.add_argument('--output', required=True, metavar='FILE')

  hex46_driver = commands.add_parser(
    'hex46-driver',
    help='build the self-hosted hex46 source-to-binary driver',
  )
  hex46_driver.add_argument('--output', required=True, metavar='FILE')

  hex47_driver = commands.add_parser(
    'hex47-driver',
    help='build the self-hosted hex47 source-to-binary driver',
  )
  hex47_driver.add_argument('--output', required=True, metavar='FILE')

  hex48_driver = commands.add_parser(
    'hex48-driver',
    help='build the self-hosted hex48 source-to-binary driver',
  )
  hex48_driver.add_argument('--output', required=True, metavar='FILE')

  hex49_driver = commands.add_parser(
    'hex49-driver',
    help='build the self-hosted hex49 source-to-binary driver',
  )
  hex49_driver.add_argument('--output', required=True, metavar='FILE')

  hex50_driver = commands.add_parser(
    'hex50-driver',
    help='build the self-hosted hex50 source-to-binary driver',
  )
  hex50_driver.add_argument('--output', required=True, metavar='FILE')

  hex51_driver = commands.add_parser(
    'hex51-driver',
    help='build the self-hosted hex51 source-to-binary driver',
  )
  hex51_driver.add_argument('--output', required=True, metavar='FILE')

  hex52_driver = commands.add_parser(
    'hex52-driver',
    help='build the self-hosted hex52 source-to-binary driver',
  )
  hex52_driver.add_argument('--output', required=True, metavar='FILE')

  hex1 = commands.add_parser(
    'hex1', help='assemble a hex1 source with the seed assembler'
  )
  hex1.add_argument('--source', required=True, metavar='FILE')
  hex1.add_argument('--output', required=True, metavar='FILE')
  hex1.add_argument('--assembler', default=None, metavar='FILE')


def run_bootstrap_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods bootstrap``.'''
  try:
    if arguments.bootstrap_command == 'list':
      for artifact in SEED.artifacts:
        print(
          f'{artifact.name} {artifact.architecture} {artifact.format} '
          f'{artifact.sha256.base32()}'
        )
      return 0
    if arguments.bootstrap_command == 'seed':
      for path in write_seed(Path(arguments.output), SEED):
        print(path)
      return 0
    if arguments.bootstrap_command == 'verify':
      artifacts = verify_seed(Path(arguments.seed))
      print(f'verified {len(artifacts)} artifact(s)')
      return 0
    if arguments.bootstrap_command == 'stage0':
      return _stage0(arguments)
    if arguments.bootstrap_command == 'stage1':
      return _stage1(arguments)
    if arguments.bootstrap_command == 'assembler':
      return _assembler(arguments)
    if arguments.bootstrap_command == 'hex1':
      return _hex1(arguments)
    if arguments.bootstrap_command == 'hex2-assembler':
      return _hex2_assembler(arguments)
    if arguments.bootstrap_command == 'hex2':
      return _hex2(arguments)
    if arguments.bootstrap_command == 'stage2':
      return _stage2(arguments)
    if arguments.bootstrap_command == 'hex3-assembler':
      return _hex3_assembler(arguments)
    if arguments.bootstrap_command == 'hex3':
      return _hex3(arguments)
    if arguments.bootstrap_command == 'stage3':
      return _stage3(arguments)
    if arguments.bootstrap_command == 'hex4-assembler':
      return _hex4_assembler(arguments)
    if arguments.bootstrap_command == 'hex4':
      return _hex4(arguments)
    if arguments.bootstrap_command == 'stage4':
      return _stage4(arguments)
    if arguments.bootstrap_command == 'hex5-assembler':
      return _hex5_assembler(arguments)
    if arguments.bootstrap_command == 'hex5':
      return _hex5(arguments)
    if arguments.bootstrap_command == 'stage5':
      return _stage5(arguments)
    if arguments.bootstrap_command == 'hex6-assembler':
      return _hex6_assembler(arguments)
    if arguments.bootstrap_command == 'hex6':
      return _hex6(arguments)
    if arguments.bootstrap_command == 'stage6':
      return _stage6(arguments)
    if arguments.bootstrap_command == 'hex7-assembler':
      return _hex7_assembler(arguments)
    if arguments.bootstrap_command == 'hex7':
      return _hex7(arguments)
    if arguments.bootstrap_command == 'stage7':
      return _stage7(arguments)
    if arguments.bootstrap_command == 'hex8-assembler':
      return _hex8_assembler(arguments)
    if arguments.bootstrap_command == 'hex8':
      return _hex8(arguments)
    if arguments.bootstrap_command == 'stage8':
      return _stage8(arguments)
    if arguments.bootstrap_command == 'hex9-assembler':
      return _hex9_assembler(arguments)
    if arguments.bootstrap_command == 'hex9':
      return _hex9(arguments)
    if arguments.bootstrap_command == 'stage9':
      return _stage9(arguments)
    if arguments.bootstrap_command == 'hex10-assembler':
      return _hex10_assembler(arguments)
    if arguments.bootstrap_command == 'hex10':
      return _hex10(arguments)
    if arguments.bootstrap_command == 'stage10':
      return _stage10(arguments)
    if arguments.bootstrap_command == 'hex11-assembler':
      return _hex11_assembler(arguments)
    if arguments.bootstrap_command == 'hex11':
      return _hex11(arguments)
    if arguments.bootstrap_command == 'linker':
      return _linker(arguments)
    if arguments.bootstrap_command == 'link':
      return _link(arguments)
    if arguments.bootstrap_command == 'stage11':
      return _stage11(arguments)
    if arguments.bootstrap_command == 'hex12-compiler':
      return _hex12_compiler(arguments)
    if arguments.bootstrap_command == 'hex12':
      return _hex12(arguments)
    if arguments.bootstrap_command == 'compile':
      return _compile(arguments)
    if arguments.bootstrap_command == 'stage12':
      return _stage12(arguments)
    if arguments.bootstrap_command == 'hex13-compiler':
      return _hex13_compiler(arguments)
    if arguments.bootstrap_command == 'hex13':
      return _hex13(arguments)
    if arguments.bootstrap_command == 'stage13':
      return _stage13(arguments)
    if arguments.bootstrap_command == 'hex14-compiler':
      return _hex14_compiler(arguments)
    if arguments.bootstrap_command == 'hex14':
      return _hex14(arguments)
    if arguments.bootstrap_command == 'stage14':
      return _stage14(arguments)
    if arguments.bootstrap_command == 'hex15-compiler':
      return _hex15_compiler(arguments)
    if arguments.bootstrap_command == 'hex15':
      return _hex15(arguments)
    if arguments.bootstrap_command == 'stage15':
      return _stage15(arguments)
    if arguments.bootstrap_command == 'hex16-compiler':
      return _hex16_compiler(arguments)
    if arguments.bootstrap_command == 'hex16':
      return _hex16(arguments)
    if arguments.bootstrap_command == 'stage16':
      return _stage16(arguments)
    if arguments.bootstrap_command == 'hex17-compiler':
      return _hex17_compiler(arguments)
    if arguments.bootstrap_command == 'hex17':
      return _hex17(arguments)
    if arguments.bootstrap_command == 'stage17':
      return _stage17(arguments)
    if arguments.bootstrap_command == 'hex18-compiler':
      return _hex18_compiler(arguments)
    if arguments.bootstrap_command == 'hex18':
      return _hex18(arguments)
    if arguments.bootstrap_command == 'stage18':
      return _stage18(arguments)
    if arguments.bootstrap_command == 'hex19-compiler':
      return _hex19_compiler(arguments)
    if arguments.bootstrap_command == 'hex19':
      return _hex19(arguments)
    if arguments.bootstrap_command == 'stage19':
      return _stage19(arguments)
    if arguments.bootstrap_command == 'hex20-compiler':
      return _hex20_compiler(arguments)
    if arguments.bootstrap_command == 'hex20':
      return _hex20(arguments)
    if arguments.bootstrap_command == 'stage20':
      return _stage20(arguments)
    if arguments.bootstrap_command == 'hex21-compiler':
      return _hex21_compiler(arguments)
    if arguments.bootstrap_command == 'hex21':
      return _hex21(arguments)
    if arguments.bootstrap_command == 'stage21':
      return _stage21(arguments)
    if arguments.bootstrap_command == 'hex22-compiler':
      return _hex22_compiler(arguments)
    if arguments.bootstrap_command == 'hex22':
      return _hex22(arguments)
    if arguments.bootstrap_command == 'stage22':
      return _stage22(arguments)
    if arguments.bootstrap_command == 'hex23-compiler':
      return _hex23_compiler(arguments)
    if arguments.bootstrap_command == 'hex23':
      return _hex23(arguments)
    if arguments.bootstrap_command == 'stage23':
      return _stage23(arguments)
    if arguments.bootstrap_command == 'hex24-compiler':
      return _hex24_compiler(arguments)
    if arguments.bootstrap_command == 'hex24':
      return _hex24(arguments)
    if arguments.bootstrap_command == 'stage24':
      return _stage24(arguments)
    if arguments.bootstrap_command == 'hex25-compiler':
      return _hex25_compiler(arguments)
    if arguments.bootstrap_command == 'hex25':
      return _hex25(arguments)
    if arguments.bootstrap_command == 'stage25':
      return _stage25(arguments)
    if arguments.bootstrap_command == 'hex26-compiler':
      return _hex26_compiler(arguments)
    if arguments.bootstrap_command == 'hex26':
      return _hex26(arguments)
    if arguments.bootstrap_command == 'stage26':
      return _stage26(arguments)
    if arguments.bootstrap_command == 'hex27-compiler':
      return _hex27_compiler(arguments)
    if arguments.bootstrap_command == 'hex27':
      return _hex27(arguments)
    if arguments.bootstrap_command == 'tokenizer':
      return _tokenizer(arguments)
    if arguments.bootstrap_command == 'hex28-compiler':
      return _hex28_compiler(arguments)
    if arguments.bootstrap_command == 'hex28':
      return _hex28(arguments)
    if arguments.bootstrap_command == 'parser':
      return _parser(arguments)
    if arguments.bootstrap_command == 'hex29-compiler':
      return _hex29_compiler(arguments)
    if arguments.bootstrap_command == 'hex29':
      return _hex29(arguments)
    if arguments.bootstrap_command == 'codegen':
      return _codegen(arguments)
    if arguments.bootstrap_command == 'hex30-compiler':
      return _hex30_compiler(arguments)
    if arguments.bootstrap_command == 'hex30':
      return _hex30(arguments)
    if arguments.bootstrap_command == 'hex34-compiler':
      return _hex34_compiler(arguments)
    if arguments.bootstrap_command == 'hex34':
      return _hex34(arguments)
    if arguments.bootstrap_command == 'hex38-assembler':
      return _hex38_assembler(arguments)
    if arguments.bootstrap_command == 'hex39-driver':
      return _hex39_driver(arguments)
    if arguments.bootstrap_command == 'hex40-compiler':
      return _hex40_compiler(arguments)
    if arguments.bootstrap_command == 'hex40':
      return _hex40(arguments)
    if arguments.bootstrap_command == 'hex40-driver':
      return _hex40_driver(arguments)
    if arguments.bootstrap_command == 'hex41-compiler':
      return _hex41_compiler(arguments)
    if arguments.bootstrap_command == 'hex41':
      return _hex41(arguments)
    if arguments.bootstrap_command == 'hex41-driver':
      return _hex41_driver(arguments)
    if arguments.bootstrap_command == 'hex42-compiler':
      return _hex42_compiler(arguments)
    if arguments.bootstrap_command == 'hex42':
      return _hex42(arguments)
    if arguments.bootstrap_command == 'hex42-driver':
      return _hex42_driver(arguments)
    if arguments.bootstrap_command == 'hex43-compiler':
      return _hex43_compiler(arguments)
    if arguments.bootstrap_command == 'hex43':
      return _hex43(arguments)
    if arguments.bootstrap_command == 'hex43-driver':
      return _hex43_driver(arguments)
    if arguments.bootstrap_command == 'hex44-compiler':
      return _hex44_compiler(arguments)
    if arguments.bootstrap_command == 'hex44':
      return _hex44(arguments)
    if arguments.bootstrap_command == 'hex44-driver':
      return _hex44_driver(arguments)
    if arguments.bootstrap_command == 'hex45-compiler':
      return _hex45_compiler(arguments)
    if arguments.bootstrap_command == 'hex45':
      return _hex45(arguments)
    if arguments.bootstrap_command == 'hex45-driver':
      return _hex45_driver(arguments)
    if arguments.bootstrap_command == 'hex46-compiler':
      return _hex46_compiler(arguments)
    if arguments.bootstrap_command == 'hex46':
      return _hex46(arguments)
    if arguments.bootstrap_command == 'hex46-driver':
      return _hex46_driver(arguments)
    if arguments.bootstrap_command == 'hex47-compiler':
      return _hex47_compiler(arguments)
    if arguments.bootstrap_command == 'hex47':
      return _hex47(arguments)
    if arguments.bootstrap_command == 'hex47-driver':
      return _hex47_driver(arguments)
    if arguments.bootstrap_command == 'hex48-compiler':
      return _hex48_compiler(arguments)
    if arguments.bootstrap_command == 'hex48':
      return _hex48(arguments)
    if arguments.bootstrap_command == 'hex48-driver':
      return _hex48_driver(arguments)
    if arguments.bootstrap_command == 'hex49-compiler':
      return _hex49_compiler(arguments)
    if arguments.bootstrap_command == 'hex49':
      return _hex49(arguments)
    if arguments.bootstrap_command == 'hex49-driver':
      return _hex49_driver(arguments)
    if arguments.bootstrap_command == 'hex50-compiler':
      return _hex50_compiler(arguments)
    if arguments.bootstrap_command == 'hex50':
      return _hex50(arguments)
    if arguments.bootstrap_command == 'hex50-driver':
      return _hex50_driver(arguments)
    if arguments.bootstrap_command == 'hex51-compiler':
      return _hex51_compiler(arguments)
    if arguments.bootstrap_command == 'hex51':
      return _hex51(arguments)
    if arguments.bootstrap_command == 'hex51-driver':
      return _hex51_driver(arguments)
    if arguments.bootstrap_command == 'hex52-compiler':
      return _hex52_compiler(arguments)
    if arguments.bootstrap_command == 'hex52':
      return _hex52(arguments)
    if arguments.bootstrap_command == 'hex52-driver':
      return _hex52_driver(arguments)
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  print('sods: unknown bootstrap command', file=sys.stderr)
  return 2


def _stage0(arguments: argparse.Namespace) -> int:
  binary = stage0_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage0 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage0: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], check=False)
  if completed.returncode != 42:
    raise SodsError(f'stage0 exited with {completed.returncode}, expected 42')
  print('stage0 exit 42')
  return 0


def _stage1(arguments: argparse.Namespace) -> int:
  binary = stage1_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage1 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage1: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'stage1\n':
    raise SodsError(
      'stage1 did not print stage1 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage1 output stage1')
  return 0


def _assembler(arguments: argparse.Namespace) -> int:
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(HEX1_ASSEMBLER_BINARY)
  output.chmod(0o755)
  print(f'hex1-assembler {output} {sha256(HEX1_ASSEMBLER_BINARY).base32()}')
  return 0


def _hex1(arguments: argparse.Namespace) -> int:
  source = Path(arguments.source).read_bytes()
  temporary: Path | None = None
  if arguments.assembler is not None:
    assembler = Path(arguments.assembler)
    assembler.parent.mkdir(parents=True, exist_ok=True)
  else:
    temporary = Path(tempfile.mkdtemp(prefix='sods-hex1-'))
    assembler = temporary / 'hex1-assembler'
  assembler.write_bytes(HEX1_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  try:
    completed = subprocess.run(
      [str(assembler)], input=source, capture_output=True, check=False
    )
    if completed.returncode != 0:
      detail = completed.stderr.decode('utf-8', 'replace').strip()
      raise SodsError(f'hex1 assembler failed: {detail or completed.returncode}')
    output = Path(arguments.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(completed.stdout)
    output.chmod(0o755)
    print(f'hex1 {output} {sha256(completed.stdout).base32()}')
    return 0
  finally:
    if temporary is not None:
      shutil.rmtree(temporary, ignore_errors=True)


def _run_tool(binary: bytes, source: bytes) -> bytes:
  temporary = Path(tempfile.mkdtemp(prefix='sods-bootstrap-'))
  try:
    tool = temporary / 'tool'
    tool.write_bytes(binary)
    tool.chmod(0o755)
    completed = subprocess.run(
      [str(tool)], input=source, capture_output=True, check=False
    )
    if completed.returncode != 0:
      detail = completed.stderr.decode('utf-8', 'replace').strip()
      raise SodsError(f'bootstrap tool failed: {detail or completed.returncode}')
    return completed.stdout
  finally:
    shutil.rmtree(temporary, ignore_errors=True)


def _hex2_assembler_binary() -> bytes:
  binary = _run_tool(HEX1_ASSEMBLER_BINARY, HEX2_ASSEMBLER_HEX1.encode())
  if binary != HEX2_ASSEMBLER_BINARY:
    raise SodsError('hex2 assembler built by hex1 does not match the seed')
  if sha256(binary) != HEX2_ASSEMBLER_SHA256:
    raise SodsError('hex2 assembler hash mismatch')
  return binary


def _hex2_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex2_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex2-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex2(arguments: argparse.Namespace) -> int:
  assembler = _hex2_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex2 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage2(arguments: argparse.Namespace) -> int:
  assembler = _hex2_assembler_binary()
  binary = _run_tool(assembler, STAGE2_SOURCE.encode())
  if sha256(binary) != STAGE2_SHA256:
    raise SodsError('stage2 built by hex2 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage2 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage2: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex2\n':
    raise SodsError(
      'stage2 did not print hex2 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage2 output hex2')
  return 0


def _hex3_assembler_binary() -> bytes:
  binary = _run_tool(HEX2_ASSEMBLER_BINARY, HEX3_ASSEMBLER_HEX2.encode())
  if binary != HEX3_ASSEMBLER_BINARY:
    raise SodsError('hex3 assembler built by hex2 does not match the seed')
  if sha256(binary) != HEX3_ASSEMBLER_SHA256:
    raise SodsError('hex3 assembler hash mismatch')
  return binary


def _hex3_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex3_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex3-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex3(arguments: argparse.Namespace) -> int:
  assembler = _hex3_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex3 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage3(arguments: argparse.Namespace) -> int:
  assembler = _hex3_assembler_binary()
  binary = _run_tool(assembler, STAGE3_SOURCE.encode())
  if sha256(binary) != STAGE3_SHA256:
    raise SodsError('stage3 built by hex3 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage3 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage3: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex3\n':
    raise SodsError(
      'stage3 did not print hex3 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage3 output hex3')
  return 0


def _hex4_assembler_binary() -> bytes:
  binary = _run_tool(HEX3_ASSEMBLER_BINARY, HEX4_ASSEMBLER_HEX3.encode())
  if binary != HEX4_ASSEMBLER_BINARY:
    raise SodsError('hex4 assembler built by hex3 does not match the seed')
  if sha256(binary) != HEX4_ASSEMBLER_SHA256:
    raise SodsError('hex4 assembler hash mismatch')
  return binary


def _hex4_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex4_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex4-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex4(arguments: argparse.Namespace) -> int:
  assembler = _hex4_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex4 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage4(arguments: argparse.Namespace) -> int:
  assembler = _hex4_assembler_binary()
  binary = _run_tool(assembler, STAGE4_SOURCE.encode())
  if sha256(binary) != STAGE4_SHA256:
    raise SodsError('stage4 built by hex4 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage4 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage4: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex4\n':
    raise SodsError(
      'stage4 did not print hex4 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage4 output hex4')
  return 0


def _hex5_assembler_binary() -> bytes:
  binary = _run_tool(HEX4_ASSEMBLER_BINARY, HEX5_ASSEMBLER_HEX4.encode())
  if binary != HEX5_ASSEMBLER_BINARY:
    raise SodsError('hex5 assembler built by hex4 does not match the seed')
  if sha256(binary) != HEX5_ASSEMBLER_SHA256:
    raise SodsError('hex5 assembler hash mismatch')
  return binary


def _hex5_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex5_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex5-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex5(arguments: argparse.Namespace) -> int:
  assembler = _hex5_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex5 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage5(arguments: argparse.Namespace) -> int:
  assembler = _hex5_assembler_binary()
  binary = _run_tool(assembler, STAGE5_SOURCE.encode())
  if sha256(binary) != STAGE5_SHA256:
    raise SodsError('stage5 built by hex5 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage5 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage5: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex5\n':
    raise SodsError(
      'stage5 did not print hex5 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage5 output hex5')
  return 0


def _hex6_assembler_binary() -> bytes:
  binary = _run_tool(HEX5_ASSEMBLER_BINARY, HEX6_ASSEMBLER_HEX5.encode())
  if binary != HEX6_ASSEMBLER_BINARY:
    raise SodsError('hex6 assembler built by hex5 does not match the seed')
  if sha256(binary) != HEX6_ASSEMBLER_SHA256:
    raise SodsError('hex6 assembler hash mismatch')
  return binary


def _hex6_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex6_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex6-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex6(arguments: argparse.Namespace) -> int:
  assembler = _hex6_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex6 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage6(arguments: argparse.Namespace) -> int:
  assembler = _hex6_assembler_binary()
  binary = _run_tool(assembler, STAGE6_SOURCE.encode())
  if sha256(binary) != STAGE6_SHA256:
    raise SodsError('stage6 built by hex6 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage6 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage6: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex6\n':
    raise SodsError(
      'stage6 did not print hex6 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage6 output hex6')
  return 0


def _hex7_assembler_binary() -> bytes:
  binary = _run_tool(HEX6_ASSEMBLER_BINARY, HEX7_ASSEMBLER_HEX6.encode())
  if binary != HEX7_ASSEMBLER_BINARY:
    raise SodsError('hex7 assembler built by hex6 does not match the seed')
  if sha256(binary) != HEX7_ASSEMBLER_SHA256:
    raise SodsError('hex7 assembler hash mismatch')
  return binary


def _hex7_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex7_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex7-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex7(arguments: argparse.Namespace) -> int:
  assembler = _hex7_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex7 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage7(arguments: argparse.Namespace) -> int:
  assembler = _hex7_assembler_binary()
  binary = _run_tool(assembler, STAGE7_SOURCE.encode())
  if sha256(binary) != STAGE7_SHA256:
    raise SodsError('stage7 built by hex7 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage7 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage7: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex7\n':
    raise SodsError(
      'stage7 did not print hex7 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage7 output hex7')
  return 0


def _hex8_assembler_binary() -> bytes:
  binary = _run_tool(HEX7_ASSEMBLER_BINARY, HEX8_ASSEMBLER_HEX7.encode())
  if binary != HEX8_ASSEMBLER_BINARY:
    raise SodsError('hex8 assembler built by hex7 does not match the seed')
  if sha256(binary) != HEX8_ASSEMBLER_SHA256:
    raise SodsError('hex8 assembler hash mismatch')
  return binary


def _hex8_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex8_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex8-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex8(arguments: argparse.Namespace) -> int:
  assembler = _hex8_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex8 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage8(arguments: argparse.Namespace) -> int:
  assembler = _hex8_assembler_binary()
  binary = _run_tool(assembler, STAGE8_SOURCE.encode())
  if sha256(binary) != STAGE8_SHA256:
    raise SodsError('stage8 built by hex8 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage8 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage8: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex8\n':
    raise SodsError(
      'stage8 did not print hex8 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage8 output hex8')
  return 0


def _hex9_assembler_binary() -> bytes:
  binary = _run_tool(HEX8_ASSEMBLER_BINARY, HEX9_ASSEMBLER_HEX8.encode())
  if binary != HEX9_ASSEMBLER_BINARY:
    raise SodsError('hex9 assembler built by hex8 does not match the seed')
  if sha256(binary) != HEX9_ASSEMBLER_SHA256:
    raise SodsError('hex9 assembler hash mismatch')
  return binary


def _hex9_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex9_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex9-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex9(arguments: argparse.Namespace) -> int:
  assembler = _hex9_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex9 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage9(arguments: argparse.Namespace) -> int:
  assembler = _hex9_assembler_binary()
  binary = _run_tool(assembler, STAGE9_SOURCE.encode())
  if sha256(binary) != STAGE9_SHA256:
    raise SodsError('stage9 built by hex9 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage9 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage9: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex9\n':
    raise SodsError(
      'stage9 did not print hex9 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage9 output hex9')
  return 0


def _hex10_assembler_binary() -> bytes:
  binary = _run_tool(HEX9_ASSEMBLER_BINARY, HEX10_ASSEMBLER_HEX9.encode())
  if binary != HEX10_ASSEMBLER_BINARY:
    raise SodsError('hex10 assembler built by hex9 does not match the seed')
  if sha256(binary) != HEX10_ASSEMBLER_SHA256:
    raise SodsError('hex10 assembler hash mismatch')
  return binary


def _hex10_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex10_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex10-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex10(arguments: argparse.Namespace) -> int:
  assembler = _hex10_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex10 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage10(arguments: argparse.Namespace) -> int:
  assembler = _hex10_assembler_binary()
  binary = _run_tool(assembler, STAGE10_SOURCE.encode())
  if sha256(binary) != STAGE10_SHA256:
    raise SodsError('stage10 built by hex10 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage10 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage10: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex10\n':
    raise SodsError(
      'stage10 did not print hex10 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage10 output hex10')
  return 0


def _hex11_assembler_binary() -> bytes:
  binary = _run_tool(HEX10_ASSEMBLER_BINARY, HEX11_ASSEMBLER_HEX10.encode())
  if binary != HEX11_ASSEMBLER_BINARY:
    raise SodsError('hex11 assembler built by hex10 does not match the seed')
  if sha256(binary) != HEX11_ASSEMBLER_SHA256:
    raise SodsError('hex11 assembler hash mismatch')
  return binary


def _hex11_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex11_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex11-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex11(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(assembler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'hex11 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex11_linker_binary() -> bytes:
  binary = _run_tool(HEX10_ASSEMBLER_BINARY, HEX11_LINKER_HEX10.encode())
  if binary != HEX11_LINKER_BINARY:
    raise SodsError('hex11 linker built by hex10 does not match the seed')
  if sha256(binary) != HEX11_LINKER_SHA256:
    raise SodsError('hex11 linker hash mismatch')
  return binary


def _linker(arguments: argparse.Namespace) -> int:
  binary = _hex11_linker_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'linker {output} {sha256(binary).base32()}')
  return 0


def _link(arguments: argparse.Namespace) -> int:
  linker = _hex11_linker_binary()
  data = b''.join(Path(name).read_bytes() for name in arguments.object)
  output_bytes = _run_tool(linker, data)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'link {output} {sha256(output_bytes).base32()}')
  return 0


def _stage11(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE11_SOURCE.encode())
  if sha256(binary) != STAGE11_SHA256:
    raise SodsError('stage11 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage11 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage11: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex11\n':
    raise SodsError(
      'stage11 did not print hex11 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage11 output hex11')
  return 0


def _hex12_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX12_COMPILER_HEX11.encode())
  if binary != HEX12_COMPILER_BINARY:
    raise SodsError('hex12 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX12_COMPILER_SHA256:
    raise SodsError('hex12 compiler hash mismatch')
  return binary


def _hex12_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex12_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex12-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex12(arguments: argparse.Namespace) -> int:
  compiler = _hex12_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex12 {output} {sha256(output_bytes).base32()}')
  return 0


def _compile(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  assembler = _hex11_assembler_binary()
  source = Path(arguments.source).read_bytes()
  hex_source = _run_tool(compiler, source)
  output_bytes = _run_tool(assembler, hex_source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  output.chmod(0o755)
  print(f'compile {output} {sha256(output_bytes).base32()}')
  return 0


def _stage12(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE12_SOURCE.encode())
  if sha256(binary) != STAGE12_SHA256:
    raise SodsError('stage12 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage12 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage12: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex12\n':
    raise SodsError(
      'stage12 did not print hex12 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage12 output hex12')
  return 0


def _hex13_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX13_COMPILER_HEX11.encode())
  if binary != HEX13_COMPILER_BINARY:
    raise SodsError('hex13 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX13_COMPILER_SHA256:
    raise SodsError('hex13 compiler hash mismatch')
  return binary


def _hex13_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex13_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex13-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex13(arguments: argparse.Namespace) -> int:
  compiler = _hex13_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex13 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage13(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE13_SOURCE.encode())
  if sha256(binary) != STAGE13_SHA256:
    raise SodsError('stage13 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage13 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage13: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex13\n':
    raise SodsError(
      'stage13 did not print hex13 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage13 output hex13')
  return 0


def _hex14_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX14_COMPILER_HEX11.encode())
  if binary != HEX14_COMPILER_BINARY:
    raise SodsError('hex14 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX14_COMPILER_SHA256:
    raise SodsError('hex14 compiler hash mismatch')
  return binary


def _hex14_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex14_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex14-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex14(arguments: argparse.Namespace) -> int:
  compiler = _hex14_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex14 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage14(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE14_SOURCE.encode())
  if sha256(binary) != STAGE14_SHA256:
    raise SodsError('stage14 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage14 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage14: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex14\n':
    raise SodsError(
      'stage14 did not print hex14 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage14 output hex14')
  return 0


def _hex15_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX15_COMPILER_HEX11.encode())
  if binary != HEX15_COMPILER_BINARY:
    raise SodsError('hex15 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX15_COMPILER_SHA256:
    raise SodsError('hex15 compiler hash mismatch')
  return binary


def _hex15_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex15_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex15-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex15(arguments: argparse.Namespace) -> int:
  compiler = _hex15_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex15 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage15(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE15_SOURCE.encode())
  if sha256(binary) != STAGE15_SHA256:
    raise SodsError('stage15 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage15 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage15: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex15\n':
    raise SodsError(
      'stage15 did not print hex15 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage15 output hex15')
  return 0


def _hex16_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX16_COMPILER_HEX11.encode())
  if binary != HEX16_COMPILER_BINARY:
    raise SodsError('hex16 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX16_COMPILER_SHA256:
    raise SodsError('hex16 compiler hash mismatch')
  return binary


def _hex16_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex16_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex16-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex16(arguments: argparse.Namespace) -> int:
  compiler = _hex16_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex16 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage16(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE16_SOURCE.encode())
  if sha256(binary) != STAGE16_SHA256:
    raise SodsError('stage16 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage16 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage16: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex16\n':
    raise SodsError(
      'stage16 did not print hex16 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage16 output hex16')
  return 0


def _hex17_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX17_COMPILER_HEX11.encode())
  if binary != HEX17_COMPILER_BINARY:
    raise SodsError('hex17 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX17_COMPILER_SHA256:
    raise SodsError('hex17 compiler hash mismatch')
  return binary


def _hex17_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex17_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex17-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex17(arguments: argparse.Namespace) -> int:
  compiler = _hex17_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex17 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage17(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE17_SOURCE.encode())
  if sha256(binary) != STAGE17_SHA256:
    raise SodsError('stage17 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage17 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage17: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex17\n':
    raise SodsError(
      'stage17 did not print hex17 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage17 output hex17')
  return 0


def _hex18_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX18_COMPILER_HEX11.encode())
  if binary != HEX18_COMPILER_BINARY:
    raise SodsError('hex18 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX18_COMPILER_SHA256:
    raise SodsError('hex18 compiler hash mismatch')
  return binary


def _hex18_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex18_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex18-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex18(arguments: argparse.Namespace) -> int:
  compiler = _hex18_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex18 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage18(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE18_SOURCE.encode())
  if sha256(binary) != STAGE18_SHA256:
    raise SodsError('stage18 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage18 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage18: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex18\n':
    raise SodsError(
      'stage18 did not print hex18 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage18 output hex18')
  return 0


def _hex19_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX19_COMPILER_HEX11.encode())
  if binary != HEX19_COMPILER_BINARY:
    raise SodsError('hex19 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX19_COMPILER_SHA256:
    raise SodsError('hex19 compiler hash mismatch')
  return binary


def _hex19_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex19_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex19-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex19(arguments: argparse.Namespace) -> int:
  compiler = _hex19_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex19 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage19(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE19_SOURCE.encode())
  if sha256(binary) != STAGE19_SHA256:
    raise SodsError('stage19 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage19 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage19: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex19\n':
    raise SodsError(
      'stage19 did not print hex19 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage19 output hex19')
  return 0


def _hex20_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX20_COMPILER_HEX11.encode())
  if binary != HEX20_COMPILER_BINARY:
    raise SodsError('hex20 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX20_COMPILER_SHA256:
    raise SodsError('hex20 compiler hash mismatch')
  return binary


def _hex20_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex20_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex20-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex20(arguments: argparse.Namespace) -> int:
  compiler = _hex20_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex20 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage20(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE20_SOURCE.encode())
  if sha256(binary) != STAGE20_SHA256:
    raise SodsError('stage20 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage20 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage20: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex20\n':
    raise SodsError(
      'stage20 did not print hex20 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage20 output hex20')
  return 0


def _hex21_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX21_COMPILER_HEX11.encode())
  if binary != HEX21_COMPILER_BINARY:
    raise SodsError('hex21 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX21_COMPILER_SHA256:
    raise SodsError('hex21 compiler hash mismatch')
  return binary


def _hex21_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex21_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex21-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex21(arguments: argparse.Namespace) -> int:
  compiler = _hex21_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex21 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage21(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE21_SOURCE.encode())
  if sha256(binary) != STAGE21_SHA256:
    raise SodsError('stage21 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage21 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage21: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex21\n':
    raise SodsError(
      'stage21 did not print hex21 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage21 output hex21')
  return 0


def _hex22_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX22_COMPILER_HEX11.encode())
  if binary != HEX22_COMPILER_BINARY:
    raise SodsError('hex22 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX22_COMPILER_SHA256:
    raise SodsError('hex22 compiler hash mismatch')
  return binary


def _hex22_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex22_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex22-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex22(arguments: argparse.Namespace) -> int:
  compiler = _hex22_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex22 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage22(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE22_SOURCE.encode())
  if sha256(binary) != STAGE22_SHA256:
    raise SodsError('stage22 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage22 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage22: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex22\n':
    raise SodsError(
      'stage22 did not print hex22 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage22 output hex22')
  return 0


def _hex23_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX23_COMPILER_HEX11.encode())
  if binary != HEX23_COMPILER_BINARY:
    raise SodsError('hex23 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX23_COMPILER_SHA256:
    raise SodsError('hex23 compiler hash mismatch')
  return binary


def _hex23_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex23_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex23-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex23(arguments: argparse.Namespace) -> int:
  compiler = _hex23_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex23 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage23(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE23_SOURCE.encode())
  if sha256(binary) != STAGE23_SHA256:
    raise SodsError('stage23 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage23 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage23: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex23\n':
    raise SodsError(
      'stage23 did not print hex23 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage23 output hex23')
  return 0


def _hex24_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX24_COMPILER_HEX11.encode())
  if binary != HEX24_COMPILER_BINARY:
    raise SodsError('hex24 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX24_COMPILER_SHA256:
    raise SodsError('hex24 compiler hash mismatch')
  return binary


def _hex24_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex24_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex24-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex24(arguments: argparse.Namespace) -> int:
  compiler = _hex24_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex24 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage24(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE24_SOURCE.encode())
  if sha256(binary) != STAGE24_SHA256:
    raise SodsError('stage24 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage24 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage24: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex24\n':
    raise SodsError(
      'stage24 did not print hex24 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage24 output hex24')
  return 0


def _hex25_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX25_COMPILER_HEX11.encode())
  if binary != HEX25_COMPILER_BINARY:
    raise SodsError('hex25 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX25_COMPILER_SHA256:
    raise SodsError('hex25 compiler hash mismatch')
  return binary


def _hex25_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex25_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex25-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex25(arguments: argparse.Namespace) -> int:
  compiler = _hex25_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex25 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage25(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE25_SOURCE.encode())
  if sha256(binary) != STAGE25_SHA256:
    raise SodsError('stage25 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage25 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage25: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex25\n':
    raise SodsError(
      'stage25 did not print hex25 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage25 output hex25')
  return 0


def _hex26_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX26_COMPILER_HEX11.encode())
  if binary != HEX26_COMPILER_BINARY:
    raise SodsError('hex26 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX26_COMPILER_SHA256:
    raise SodsError('hex26 compiler hash mismatch')
  return binary


def _hex26_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex26_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex26-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex26(arguments: argparse.Namespace) -> int:
  compiler = _hex26_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex26 {output} {sha256(output_bytes).base32()}')
  return 0


def _stage26(arguments: argparse.Namespace) -> int:
  assembler = _hex11_assembler_binary()
  binary = _run_tool(assembler, STAGE26_SOURCE.encode())
  if sha256(binary) != STAGE26_SHA256:
    raise SodsError('stage26 built by hex11 does not match the seed')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'stage26 {output} {sha256(binary).base32()}')
  if not arguments.run:
    return 0
  machine = platform.machine().lower()
  if sys.platform != 'linux' or machine not in {'x86_64', 'amd64'}:
    print('stage26: --run skipped; it needs Linux x86-64')
    return 0
  completed = subprocess.run([str(output)], capture_output=True, check=False)
  if completed.returncode != 0 or completed.stdout != b'hex26\n':
    raise SodsError(
      'stage26 did not print hex26 and exit 0: '
      f'status {completed.returncode}, output {completed.stdout!r}'
    )
  print('stage26 output hex26')
  return 0


def _hex27_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX27_COMPILER_HEX11.encode())
  if binary != HEX27_COMPILER_BINARY:
    raise SodsError('hex27 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX27_COMPILER_SHA256:
    raise SodsError('hex27 compiler hash mismatch')
  return binary


def _hex27_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex27_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex27-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex27(arguments: argparse.Namespace) -> int:
  compiler = _hex27_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex27 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex28_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX28_COMPILER_HEX11.encode())
  if binary != HEX28_COMPILER_BINARY:
    raise SodsError('hex28 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX28_COMPILER_SHA256:
    raise SodsError('hex28 compiler hash mismatch')
  return binary


def _hex28_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex28_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex28-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex28(arguments: argparse.Namespace) -> int:
  compiler = _hex28_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex28 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex29_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX29_COMPILER_HEX11.encode())
  if binary != HEX29_COMPILER_BINARY:
    raise SodsError('hex29 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX29_COMPILER_SHA256:
    raise SodsError('hex29 compiler hash mismatch')
  return binary


def _hex29_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex29_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex29-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex29(arguments: argparse.Namespace) -> int:
  compiler = _hex29_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex29 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex30_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX30_COMPILER_HEX11.encode())
  if binary != HEX30_COMPILER_BINARY:
    raise SodsError('hex30 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX30_COMPILER_SHA256:
    raise SodsError('hex30 compiler hash mismatch')
  return binary


def _hex30_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex30_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex30-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex30(arguments: argparse.Namespace) -> int:
  compiler = _hex30_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex30 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex34_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX34_COMPILER_HEX11.encode())
  if binary != HEX34_COMPILER_BINARY:
    raise SodsError('hex34 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX34_COMPILER_SHA256:
    raise SodsError('hex34 compiler hash mismatch')
  return binary


def _hex34_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex34_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex34-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex52_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX52_COMPILER_HEX11.encode())
  if binary != HEX52_COMPILER_BINARY:
    raise SodsError('hex52 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX52_COMPILER_SHA256:
    raise SodsError('hex52 compiler hash mismatch')
  return binary


def _hex52_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex52_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex52-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex52(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex52 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex52_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX52_DRIVER_HEX11.encode())
  if binary != HEX52_DRIVER_BINARY:
    raise SodsError('hex52 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX52_DRIVER_SHA256:
    raise SodsError('hex52 driver hash mismatch')
  return binary


def _hex52_driver(arguments: argparse.Namespace) -> int:
  binary = _hex52_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex52-driver {output} {sha256(binary).base32()}')
  return 0


def _hex51_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX51_COMPILER_HEX11.encode())
  if binary != HEX51_COMPILER_BINARY:
    raise SodsError('hex51 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX51_COMPILER_SHA256:
    raise SodsError('hex51 compiler hash mismatch')
  return binary


def _hex51_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex51_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex51-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex51(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex51 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex51_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX51_DRIVER_HEX11.encode())
  if binary != HEX51_DRIVER_BINARY:
    raise SodsError('hex51 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX51_DRIVER_SHA256:
    raise SodsError('hex51 driver hash mismatch')
  return binary


def _hex51_driver(arguments: argparse.Namespace) -> int:
  binary = _hex51_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex51-driver {output} {sha256(binary).base32()}')
  return 0


def _hex50_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX50_COMPILER_HEX11.encode())
  if binary != HEX50_COMPILER_BINARY:
    raise SodsError('hex50 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX50_COMPILER_SHA256:
    raise SodsError('hex50 compiler hash mismatch')
  return binary


def _hex50_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex50_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex50-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex50(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex50 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex50_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX50_DRIVER_HEX11.encode())
  if binary != HEX50_DRIVER_BINARY:
    raise SodsError('hex50 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX50_DRIVER_SHA256:
    raise SodsError('hex50 driver hash mismatch')
  return binary


def _hex50_driver(arguments: argparse.Namespace) -> int:
  binary = _hex50_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex50-driver {output} {sha256(binary).base32()}')
  return 0


def _hex49_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX49_COMPILER_HEX11.encode())
  if binary != HEX49_COMPILER_BINARY:
    raise SodsError('hex49 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX49_COMPILER_SHA256:
    raise SodsError('hex49 compiler hash mismatch')
  return binary


def _hex49_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex49_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex49-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex49(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex49 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex49_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX49_DRIVER_HEX11.encode())
  if binary != HEX49_DRIVER_BINARY:
    raise SodsError('hex49 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX49_DRIVER_SHA256:
    raise SodsError('hex49 driver hash mismatch')
  return binary


def _hex49_driver(arguments: argparse.Namespace) -> int:
  binary = _hex49_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex49-driver {output} {sha256(binary).base32()}')
  return 0


def _hex48_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX48_COMPILER_HEX11.encode())
  if binary != HEX48_COMPILER_BINARY:
    raise SodsError('hex48 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX48_COMPILER_SHA256:
    raise SodsError('hex48 compiler hash mismatch')
  return binary


def _hex48_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex48_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex48-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex48(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex48 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex48_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX48_DRIVER_HEX11.encode())
  if binary != HEX48_DRIVER_BINARY:
    raise SodsError('hex48 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX48_DRIVER_SHA256:
    raise SodsError('hex48 driver hash mismatch')
  return binary


def _hex48_driver(arguments: argparse.Namespace) -> int:
  binary = _hex48_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex48-driver {output} {sha256(binary).base32()}')
  return 0


def _hex47_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX47_COMPILER_HEX11.encode())
  if binary != HEX47_COMPILER_BINARY:
    raise SodsError('hex47 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX47_COMPILER_SHA256:
    raise SodsError('hex47 compiler hash mismatch')
  return binary


def _hex47_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex47_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex47-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex47(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex47 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex47_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX47_DRIVER_HEX11.encode())
  if binary != HEX47_DRIVER_BINARY:
    raise SodsError('hex47 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX47_DRIVER_SHA256:
    raise SodsError('hex47 driver hash mismatch')
  return binary


def _hex47_driver(arguments: argparse.Namespace) -> int:
  binary = _hex47_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex47-driver {output} {sha256(binary).base32()}')
  return 0


def _hex46_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX46_COMPILER_HEX11.encode())
  if binary != HEX46_COMPILER_BINARY:
    raise SodsError('hex46 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX46_COMPILER_SHA256:
    raise SodsError('hex46 compiler hash mismatch')
  return binary


def _hex46_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex46_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex46-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex46(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex46 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex46_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX46_DRIVER_HEX11.encode())
  if binary != HEX46_DRIVER_BINARY:
    raise SodsError('hex46 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX46_DRIVER_SHA256:
    raise SodsError('hex46 driver hash mismatch')
  return binary


def _hex46_driver(arguments: argparse.Namespace) -> int:
  binary = _hex46_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex46-driver {output} {sha256(binary).base32()}')
  return 0


def _hex45_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX45_COMPILER_HEX11.encode())
  if binary != HEX45_COMPILER_BINARY:
    raise SodsError('hex45 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX45_COMPILER_SHA256:
    raise SodsError('hex45 compiler hash mismatch')
  return binary


def _hex45_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex45_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex45-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex45(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex45 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex45_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX45_DRIVER_HEX11.encode())
  if binary != HEX45_DRIVER_BINARY:
    raise SodsError('hex45 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX45_DRIVER_SHA256:
    raise SodsError('hex45 driver hash mismatch')
  return binary


def _hex45_driver(arguments: argparse.Namespace) -> int:
  binary = _hex45_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex45-driver {output} {sha256(binary).base32()}')
  return 0


def _hex44_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX44_COMPILER_HEX11.encode())
  if binary != HEX44_COMPILER_BINARY:
    raise SodsError('hex44 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX44_COMPILER_SHA256:
    raise SodsError('hex44 compiler hash mismatch')
  return binary


def _hex44_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex44_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex44-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex44(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex44 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex44_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX44_DRIVER_HEX11.encode())
  if binary != HEX44_DRIVER_BINARY:
    raise SodsError('hex44 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX44_DRIVER_SHA256:
    raise SodsError('hex44 driver hash mismatch')
  return binary


def _hex44_driver(arguments: argparse.Namespace) -> int:
  binary = _hex44_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex44-driver {output} {sha256(binary).base32()}')
  return 0


def _hex43_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX43_COMPILER_HEX11.encode())
  if binary != HEX43_COMPILER_BINARY:
    raise SodsError('hex43 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX43_COMPILER_SHA256:
    raise SodsError('hex43 compiler hash mismatch')
  return binary


def _hex43_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex43_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex43-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex43(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex43 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex43_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX43_DRIVER_HEX11.encode())
  if binary != HEX43_DRIVER_BINARY:
    raise SodsError('hex43 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX43_DRIVER_SHA256:
    raise SodsError('hex43 driver hash mismatch')
  return binary


def _hex43_driver(arguments: argparse.Namespace) -> int:
  binary = _hex43_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex43-driver {output} {sha256(binary).base32()}')
  return 0


def _hex42_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX42_COMPILER_HEX11.encode())
  if binary != HEX42_COMPILER_BINARY:
    raise SodsError('hex42 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX42_COMPILER_SHA256:
    raise SodsError('hex42 compiler hash mismatch')
  return binary


def _hex42_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex42_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex42-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex42(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex42 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex42_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX42_DRIVER_HEX11.encode())
  if binary != HEX42_DRIVER_BINARY:
    raise SodsError('hex42 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX42_DRIVER_SHA256:
    raise SodsError('hex42 driver hash mismatch')
  return binary


def _hex42_driver(arguments: argparse.Namespace) -> int:
  binary = _hex42_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex42-driver {output} {sha256(binary).base32()}')
  return 0


def _hex41_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX41_COMPILER_HEX11.encode())
  if binary != HEX41_COMPILER_BINARY:
    raise SodsError('hex41 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX41_COMPILER_SHA256:
    raise SodsError('hex41 compiler hash mismatch')
  return binary


def _hex41_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex41_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex41-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex41(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex41 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex41_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX41_DRIVER_HEX11.encode())
  if binary != HEX41_DRIVER_BINARY:
    raise SodsError('hex41 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX41_DRIVER_SHA256:
    raise SodsError('hex41 driver hash mismatch')
  return binary


def _hex41_driver(arguments: argparse.Namespace) -> int:
  binary = _hex41_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex41-driver {output} {sha256(binary).base32()}')
  return 0


def _hex40_compiler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX40_COMPILER_HEX11.encode())
  if binary != HEX40_COMPILER_BINARY:
    raise SodsError('hex40 compiler built by hex11 does not match the seed')
  if sha256(binary) != HEX40_COMPILER_SHA256:
    raise SodsError('hex40 compiler hash mismatch')
  return binary


def _hex40_compiler(arguments: argparse.Namespace) -> int:
  binary = _hex40_compiler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex40-compiler {output} {sha256(binary).base32()}')
  return 0


def _hex40(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex40 {output} {sha256(output_bytes).base32()}')
  return 0


def _hex40_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX40_DRIVER_HEX11.encode())
  if binary != HEX40_DRIVER_BINARY:
    raise SodsError('hex40 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX40_DRIVER_SHA256:
    raise SodsError('hex40 driver hash mismatch')
  return binary


def _hex40_driver(arguments: argparse.Namespace) -> int:
  binary = _hex40_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex40-driver {output} {sha256(binary).base32()}')
  return 0


def _hex39_driver_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX39_DRIVER_HEX11.encode())
  if binary != HEX39_DRIVER_BINARY:
    raise SodsError('hex39 driver built by hex11 does not match the seed')
  if sha256(binary) != HEX39_DRIVER_SHA256:
    raise SodsError('hex39 driver hash mismatch')
  return binary


def _hex39_driver(arguments: argparse.Namespace) -> int:
  binary = _hex39_driver_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex39-driver {output} {sha256(binary).base32()}')
  return 0


def _hex38_assembler_binary() -> bytes:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX38_ASSEMBLER_HEX11.encode())
  if binary != HEX38_ASSEMBLER_BINARY:
    raise SodsError('hex38 assembler built by hex11 does not match the seed')
  if sha256(binary) != HEX38_ASSEMBLER_SHA256:
    raise SodsError('hex38 assembler hash mismatch')
  return binary


def _hex38_assembler(arguments: argparse.Namespace) -> int:
  binary = _hex38_assembler_binary()
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'hex38-assembler {output} {sha256(binary).base32()}')
  return 0


def _hex34(arguments: argparse.Namespace) -> int:
  compiler = _hex52_compiler_binary()
  source = Path(arguments.source).read_bytes()
  output_bytes = _run_tool(compiler, source)
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(output_bytes)
  print(f'hex34 {output} {sha256(output_bytes).base32()}')
  return 0


def _codegen(arguments: argparse.Namespace) -> int:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX52_CODEGEN_HEX11.encode())
  if binary != HEX52_CODEGEN_BINARY:
    raise SodsError('hex52 codegen built by hex11 does not match the seed')
  if sha256(binary) != HEX52_CODEGEN_SHA256:
    raise SodsError('hex52 codegen hash mismatch')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'codegen {output} {sha256(binary).base32()}')
  return 0


def _parser(arguments: argparse.Namespace) -> int:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX28_PARSER_HEX11.encode())
  if binary != HEX28_PARSER_BINARY:
    raise SodsError('hex28 parser built by hex11 does not match the seed')
  if sha256(binary) != HEX28_PARSER_SHA256:
    raise SodsError('hex28 parser hash mismatch')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'parser {output} {sha256(binary).base32()}')
  return 0


def _tokenizer(arguments: argparse.Namespace) -> int:
  binary = _run_tool(HEX11_ASSEMBLER_BINARY, HEX27_TOKENIZER_HEX11.encode())
  if binary != HEX27_TOKENIZER_BINARY:
    raise SodsError('hex27 tokenizer built by hex11 does not match the seed')
  if sha256(binary) != HEX27_TOKENIZER_SHA256:
    raise SodsError('hex27 tokenizer hash mismatch')
  output = Path(arguments.output)
  output.parent.mkdir(parents=True, exist_ok=True)
  output.write_bytes(binary)
  output.chmod(0o755)
  print(f'tokenizer {output} {sha256(binary).base32()}')
  return 0
