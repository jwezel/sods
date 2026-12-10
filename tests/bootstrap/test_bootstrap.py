from __future__ import annotations

import platform
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from sods.bootstrap import (
  EXIT42_HEX0,
  EXIT42_SHA256,
  HEX1_ASSEMBLER_BINARY,
  HEX1_ASSEMBLER_SHA256,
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
  STAGE1_BINARY,
  STAGE1_SHA256,
  STAGE1_SOURCE,
  STAGE2_BINARY,
  STAGE2_SHA256,
  STAGE2_SOURCE,
  STAGE3_BINARY,
  STAGE3_SHA256,
  STAGE3_SOURCE,
  STAGE4_BINARY,
  STAGE4_SHA256,
  STAGE4_SOURCE,
  STAGE5_BINARY,
  STAGE5_SHA256,
  STAGE5_SOURCE,
  STAGE6_BINARY,
  STAGE6_SHA256,
  STAGE6_SOURCE,
  STAGE7_BINARY,
  STAGE7_SHA256,
  STAGE7_SOURCE,
  STAGE8_BINARY,
  STAGE8_SHA256,
  STAGE8_SOURCE,
  STAGE9_BINARY,
  STAGE9_SHA256,
  STAGE9_SOURCE,
  STAGE10_BINARY,
  STAGE10_SHA256,
  STAGE10_SOURCE,
  STAGE11_BINARY,
  STAGE11_SHA256,
  STAGE11_SOURCE,
  STAGE12_BINARY,
  STAGE12_PROGRAM_SOURCE,
  STAGE12_SHA256,
  STAGE12_SOURCE,
  STAGE13_BINARY,
  STAGE13_PROGRAM_SOURCE,
  STAGE13_SHA256,
  STAGE13_SOURCE,
  STAGE14_BINARY,
  STAGE14_PROGRAM_SOURCE,
  STAGE14_SHA256,
  STAGE14_SOURCE,
  STAGE15_BINARY,
  STAGE15_PROGRAM_SOURCE,
  STAGE15_SHA256,
  STAGE15_SOURCE,
  STAGE16_BINARY,
  STAGE16_PROGRAM_SOURCE,
  STAGE16_SHA256,
  STAGE16_SOURCE,
  STAGE17_BINARY,
  STAGE17_PROGRAM_SOURCE,
  STAGE17_SHA256,
  STAGE17_SOURCE,
  STAGE18_BINARY,
  STAGE18_PROGRAM_SOURCE,
  STAGE18_SHA256,
  STAGE18_SOURCE,
  STAGE19_BINARY,
  STAGE19_PROGRAM_SOURCE,
  STAGE19_SHA256,
  STAGE19_SOURCE,
  STAGE20_BINARY,
  STAGE20_PROGRAM_SOURCE,
  STAGE20_SHA256,
  STAGE20_SOURCE,
  STAGE21_BINARY,
  STAGE21_PROGRAM_SOURCE,
  STAGE21_SHA256,
  STAGE21_SOURCE,
  STAGE22_BINARY,
  STAGE22_PROGRAM_SOURCE,
  STAGE22_SHA256,
  STAGE22_SOURCE,
  STAGE23_BINARY,
  STAGE23_PROGRAM_SOURCE,
  STAGE23_SHA256,
  STAGE23_SOURCE,
  STAGE24_BINARY,
  STAGE24_PROGRAM_SOURCE,
  STAGE24_SHA256,
  STAGE24_SOURCE,
  STAGE25_BINARY,
  STAGE25_PROGRAM_SOURCE,
  STAGE25_SHA256,
  STAGE25_SOURCE,
  STAGE26_BINARY,
  STAGE26_PROGRAM_SOURCE,
  STAGE26_SHA256,
  STAGE26_SOURCE,
  BootstrapError,
  assemble_hex0,
  assemble_hex1,
  assemble_hex2,
  assemble_hex3,
  assemble_hex4,
  assemble_hex5,
  assemble_hex6,
  assemble_hex7,
  assemble_hex8,
  assemble_hex9,
  assemble_hex10,
  assemble_hex11,
  link_hex11,
  stage0_binary,
  stage1_binary,
  verify_seed,
  write_seed,
)
from sods.bootstrap.stage9 import CODE_SOURCE as STAGE9_CODE_SOURCE
from sods.cli.main import main
from sods.core.hashing import sha256

X86_64_LINUX = sys.platform == 'linux' and platform.machine().lower() in {
  'x86_64',
  'amd64',
}


def _run_binary(binary: bytes, source: bytes) -> bytes:
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'tool'
    path.write_bytes(binary)
    path.chmod(0o755)
    completed = subprocess.run(
      [str(path)], input=source, capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    return completed.stdout


def _elf_header(size: int, entry: int = 0x400078) -> bytes:
  ident = b'\x7fELF' + bytes([2, 1, 1, 0]) + b'\x00' * 8
  return (
    ident
    + struct.pack(
      '<HHIQQQIHHHHHH', 2, 0x3E, 1, entry, 0x40, 0, 0, 0x40, 0x38, 1, 0, 0, 0
    )
    + struct.pack('<IIQQQQQQ', 1, 5, 0, 0x400000, 0x400000, size, size, 0x1000)
  )


def _hex_text(data: bytes) -> str:
  return '\n'.join(
    ' '.join(f'{byte:02x}' for byte in data[index : index + 16])
    for index in range(0, len(data), 16)
  )


def _linked_object_sources() -> tuple[str, str]:
  code = '''b8 01 00 00 00
bf 01 00 00 00
be +message
ba 06 00 00 00
0f 05
b8 3c 00 00 00
31 ff
0f 05
'''
  message = b'hex11\n'
  size = 0x78 + len(message)
  for token in code.split():
    size += 4 if token.startswith('+') else 1
  header = _elf_header(size)
  first = '.object\n.extern message\n' + _hex_text(header) + '\n' + code
  second = '.object\n.global message\n:message\n.ascii "hex11\\n"\n'
  return first, second


def _tokens(source: str) -> str:
  output: list[str] = []
  index = 0
  while index < len(source):
    character = source[index]
    if character in ' \t\r\n':
      index += 1
    elif character.isdigit():
      end = index
      while end < len(source) and source[end].isdigit():
        end += 1
      output.append('num ' + source[index:end])
      index = end
    elif character.isalpha() or character == '_':
      end = index
      while end < len(source) and (source[end].isalnum() or source[end] == '_'):
        end += 1
      output.append('id ' + source[index:end])
      index = end
    elif character == '"':
      index += 1
      data = bytearray()
      while index < len(source) and source[index] != '"':
        current = source[index]
        if current == '\\':
          index += 1
          if index >= len(source):
            break
          escape = source[index]
          if escape == 'n':
            data.append(10)
          elif escape == 't':
            data.append(9)
          elif escape == '0':
            data.append(0)
          elif escape == '\\':
            data.append(92)
          elif escape == '"':
            data.append(34)
          else:
            data.extend(escape.encode())
          index += 1
        else:
          data.extend(current.encode())
          index += 1
      index += 1
      output.append('str ' + ''.join(f'{byte:02x}' for byte in data))
    else:
      pair = source[index : index + 2]
      if pair in {'==', '!=', '<=', '>=', '->'}:
        output.append('op ' + pair)
        index += 2
      else:
        output.append('op ' + character)
        index += 1
  output.append('eof')
  return '\n'.join(output) + '\n'


class _RefParser:
  def __init__(self, source: str) -> None:
    self.tokens: list[tuple[str, str]] = []
    index = 0
    while index < len(source):
      character = source[index]
      if character in ' \t\r\n':
        index += 1
      elif character.isdigit():
        end = index
        while end < len(source) and source[end].isdigit():
          end += 1
        self.tokens.append(('num', source[index:end]))
        index = end
      elif character.isalpha() or character == '_':
        end = index
        while end < len(source) and (source[end].isalnum() or source[end] == '_'):
          end += 1
        self.tokens.append(('id', source[index:end]))
        index = end
      else:
        pair = source[index : index + 2]
        if pair in {'==', '!=', '<=', '>=', '->'}:
          self.tokens.append(('op', pair))
          index += 2
        else:
          self.tokens.append(('op', character))
          index += 1
    self.tokens.append(('eof', ''))
    self.index = 0

  def text(self) -> str:
    return self.tokens[self.index][1]

  def kind(self) -> str:
    return self.tokens[self.index][0]

  def advance(self) -> tuple[str, str]:
    token = self.tokens[self.index]
    self.index += 1
    return token

  def expect(self, text: str) -> None:
    assert self.text() == text, (self.text(), text)
    self.advance()

  def program(self) -> str:
    items: list[str] = []
    while self.kind() != 'eof':
      items.append(self.item())
    return '(program' + ''.join(' ' + item for item in items) + ')'

  def item(self) -> str:
    if self.text() == 'fn':
      return self.function()
    return self.statement()

  def function(self) -> str:
    self.expect('fn')
    name = self.advance()[1]
    self.expect('(')
    params: list[str] = []
    if self.text() != ')':
      while True:
        param_name = self.advance()[1]
        param_type = 'int'
        if self.text() == ':':
          self.advance()
          param_type = self.advance()[1]
        params.append(f'(param {param_name} {param_type})')
        if self.text() == ',':
          self.advance()
          continue
        break
    self.expect(')')
    result = 'int'
    if self.text() == '->':
      self.advance()
      result = self.advance()[1]
    body = self.block()
    tail = ''.join(' ' + param for param in params)
    return f'(fn {name} (params{tail}) (ret {result}) {body})'

  def block(self) -> str:
    self.expect('{')
    statements: list[str] = []
    while self.text() != '}':
      statements.append(self.statement())
    self.advance()
    return '(block' + ''.join(' ' + statement for statement in statements) + ')'

  def statement(self) -> str:
    if self.text() == 'let':
      self.advance()
      name = self.advance()[1]
      self.expect('=')
      value = self.expression()
      self.expect(';')
      return f'(let {name} {value})'
    if self.text() in {'putchar', 'puts', 'return'}:
      head = self.advance()[1]
      value = self.expression()
      self.expect(';')
      return f'({head} {value})'
    if self.text() == 'if':
      self.advance()
      self.expect('(')
      condition = self.expression()
      self.expect(')')
      then = self.block()
      if self.text() == 'else':
        self.advance()
        other = self.block()
        return f'(if {condition} {then} {other})'
      return f'(if {condition} {then})'
    if self.text() == 'while':
      self.advance()
      self.expect('(')
      condition = self.expression()
      self.expect(')')
      body = self.block()
      return f'(while {condition} {body})'
    if self.text() == '{':
      return self.block()
    name = self.advance()[1]
    self.expect('=')
    value = self.expression()
    self.expect(';')
    return f'(set {name} {value})'

  def expression(self) -> str:
    left = self.additive()
    if self.text() in {'==', '!=', '<', '<=', '>', '>='}:
      operator = self.advance()[1]
      right = self.additive()
      return f'(cmp {operator} {left} {right})'
    return left

  def additive(self) -> str:
    left = self.term()
    while self.text() in {'+', '-'}:
      operator = self.advance()[1]
      right = self.term()
      left = f'(bin {operator} {left} {right})'
    return left

  def term(self) -> str:
    left = self.factor()
    while self.text() == '*':
      operator = self.advance()[1]
      right = self.factor()
      left = f'(bin {operator} {left} {right})'
    return left

  def factor(self) -> str:
    if self.kind() == 'num':
      return f'(num {self.advance()[1]})'
    if self.kind() == 'id':
      name = self.advance()[1]
      if self.text() == '(':
        self.advance()
        arguments: list[str] = []
        if self.text() != ')':
          while True:
            arguments.append(self.expression())
            if self.text() == ',':
              self.advance()
              continue
            break
        self.expect(')')
        tail = ''.join(' ' + argument for argument in arguments)
        return f'(call {name}{tail})'
      return f'(id {name})'
    self.expect('(')
    inner = self.expression()
    self.expect(')')
    return inner


def _ast(source: str) -> str:
  return _RefParser(source).program()


def test_assemble_hex0() -> None:
  assert assemble_hex0('de ad be ef # comment\n') == bytes.fromhex('deadbeef')
  assert assemble_hex0('') == b''
  with pytest.raises(BootstrapError, match='odd'):
    assemble_hex0('abc')
  with pytest.raises(BootstrapError, match='invalid'):
    assemble_hex0('zz')


def test_stage0_binary_matches_the_manifest() -> None:
  binary = stage0_binary()
  assert len(binary) == 132
  assert binary == assemble_hex0(EXIT42_HEX0)
  assert sha256(binary) == EXIT42_SHA256


def test_assemble_hex1_labels_and_references() -> None:
  assert assemble_hex1('e8 !target\n:target\n90\n') == bytes.fromhex('e80000000090')
  assert assemble_hex1('eb !end\n90\n:end\n') == bytes.fromhex('eb0100000090')
  with pytest.raises(BootstrapError, match='undefined'):
    assemble_hex1('!missing\n')
  with pytest.raises(BootstrapError, match='duplicate'):
    assemble_hex1(':same\n:same\n')


def test_stage1_binary_matches_the_manifest() -> None:
  binary = stage1_binary()
  assert binary == assemble_hex1(STAGE1_SOURCE)
  assert sha256(binary) == STAGE1_SHA256


def test_hex1_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assert len(HEX1_ASSEMBLER_BINARY) == 9256
  assert sha256(HEX1_ASSEMBLER_BINARY) == HEX1_ASSEMBLER_SHA256
  assembler = tmp_path / 'hex1-assembler'
  assembler.write_bytes(HEX1_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    'de ad be ef # comment\n',
    'e8 !target\n:target\n90\n',
    'eb !end\n90\n:end\n',
    STAGE1_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex1(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex1_assembler_builds_a_runnable_stage1(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex1-assembler'
  assembler.write_bytes(HEX1_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE1_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE1_BINARY
  stage = tmp_path / 'stage1'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'stage1\n'


def test_hex1_builds_the_hex2_assembler() -> None:
  assembler = _run_binary(HEX1_ASSEMBLER_BINARY, HEX2_ASSEMBLER_HEX1.encode())
  assert assembler == HEX2_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX2_ASSEMBLER_SHA256


def test_hex2_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex2-assembler'
  assembler.write_bytes(HEX2_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '48 be @message\n:message\n90\n',
    'e8 !target\n:target\n90\n',
    STAGE2_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex2(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex2_builds_a_runnable_stage2(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex2-assembler'
  assembler.write_bytes(HEX2_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE2_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE2_BINARY
  stage = tmp_path / 'stage2'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex2\n'


def test_hex2_builds_the_hex3_assembler() -> None:
  assembler = _run_binary(HEX2_ASSEMBLER_BINARY, HEX3_ASSEMBLER_HEX2.encode())
  assert assembler == HEX3_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX3_ASSEMBLER_SHA256


def test_hex3_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex3-assembler'
  assembler.write_bytes(HEX3_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    'eb ~start\n90\n:start\nbe +message\n:message\n90\n',
    '48 be @message\n:message\n90\n',
    STAGE3_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex3(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex3_builds_a_runnable_stage3(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex3-assembler'
  assembler.write_bytes(HEX3_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE3_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE3_BINARY
  stage = tmp_path / 'stage3'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex3\n'


def test_hex3_builds_the_hex4_assembler() -> None:
  assembler = _run_binary(HEX3_ASSEMBLER_BINARY, HEX4_ASSEMBLER_HEX3.encode())
  assert assembler == HEX4_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX4_ASSEMBLER_SHA256


def test_hex4_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex4-assembler'
  assembler.write_bytes(HEX4_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '.byte 0x41\n.word 0x4243\n.long 0x44454647\n.quad 0x0102030405060708\n',
    'eb ~start\n90\n:start\nbe +message\n:message\n.byte 0x90\n',
    STAGE4_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex4(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex4_builds_a_runnable_stage4(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex4-assembler'
  assembler.write_bytes(HEX4_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE4_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE4_BINARY
  stage = tmp_path / 'stage4'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex4\n'


def test_hex4_builds_the_hex5_assembler() -> None:
  assembler = _run_binary(HEX4_ASSEMBLER_BINARY, HEX5_ASSEMBLER_HEX4.encode())
  assert assembler == HEX5_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX5_ASSEMBLER_SHA256


def test_hex5_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex5-assembler'
  assembler.write_bytes(HEX5_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '.ascii "A\\n"\n.zero 3\n',
    'eb ~start\n90\n:start\nbe +message\n:message\n.ascii "x"\n',
    STAGE5_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex5(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex5_builds_a_runnable_stage5(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex5-assembler'
  assembler.write_bytes(HEX5_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE5_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE5_BINARY
  stage = tmp_path / 'stage5'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex5\n'


def test_hex5_builds_the_hex6_assembler() -> None:
  assembler = _run_binary(HEX5_ASSEMBLER_BINARY, HEX6_ASSEMBLER_HEX5.encode())
  assert assembler == HEX6_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX6_ASSEMBLER_SHA256


def test_hex6_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex6-assembler'
  assembler.write_bytes(HEX6_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '.org 0x400004\n.long t\n:t\n.zero 2\n',
    '.org 0x400008\n.quad t\n:t\n',
    STAGE6_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex6(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex6_builds_a_runnable_stage6(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex6-assembler'
  assembler.write_bytes(HEX6_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE6_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE6_BINARY
  stage = tmp_path / 'stage6'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex6\n'


def test_hex6_builds_the_hex7_assembler() -> None:
  assembler = _run_binary(HEX6_ASSEMBLER_BINARY, HEX7_ASSEMBLER_HEX6.encode())
  assert assembler == HEX7_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX7_ASSEMBLER_SHA256


def test_hex7_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex7-assembler'
  assembler.write_bytes(HEX7_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '.org 0x400004\n.long t+2\n:t\n.byte t-0x400000\n',
    '.org 0x400008\n.quad t+8\n:t\n',
    STAGE7_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex7(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex7_builds_a_runnable_stage7(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex7-assembler'
  assembler.write_bytes(HEX7_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE7_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE7_BINARY
  stage = tmp_path / 'stage7'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex7\n'


def test_hex7_builds_the_hex8_assembler() -> None:
  assembler = _run_binary(HEX7_ASSEMBLER_BINARY, HEX8_ASSEMBLER_HEX7.encode())
  assert assembler == HEX8_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX8_ASSEMBLER_SHA256


def test_hex8_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex8-assembler'
  assembler.write_bytes(HEX8_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '.equ off, 4\n.equ ptr, t+2\n.org 0x400004\n.long ptr\n:t\n.byte off\n',
    '.equ off 4\n.equ val off+1\n.long val\n',
    STAGE8_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex8(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex8_builds_a_runnable_stage8(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex8-assembler'
  assembler.write_bytes(HEX8_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE8_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE8_BINARY
  stage = tmp_path / 'stage8'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex8\n'


def test_hex8_builds_the_hex9_assembler() -> None:
  assembler = _run_binary(HEX8_ASSEMBLER_BINARY, HEX9_ASSEMBLER_HEX8.encode())
  assert assembler == HEX9_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX9_ASSEMBLER_SHA256


def test_hex9_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex9-assembler'
  assembler.write_bytes(HEX9_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  part = tmp_path / 'part.hex9'
  part.write_text('.equ off, 4\n')
  nested = tmp_path / 'nested.hex9'
  nested.write_text(f'.include "{part}"\n')
  sources = (
    f'.include "{nested}"\n.org 0x400004\n.byte off\n',
    '.equ off 4\n.equ val off+1\n.long val\n',
    STAGE9_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex9(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex9_include_composes_a_runnable_stage9(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex9-assembler'
  assembler.write_bytes(HEX9_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  body = tmp_path / 'body.hex9'
  body.write_text(STAGE9_CODE_SOURCE, encoding='utf-8')
  header = STAGE9_SOURCE[: -len(STAGE9_CODE_SOURCE)]
  source = header + f'.include "{body}"\n'
  completed = subprocess.run(
    [str(assembler)], input=source.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE9_BINARY
  stage = tmp_path / 'stage9'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex9\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex9_builds_a_runnable_stage9(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex9-assembler'
  assembler.write_bytes(HEX9_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE9_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE9_BINARY
  stage = tmp_path / 'stage9'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex9\n'


def test_hex9_builds_the_hex10_assembler() -> None:
  assembler = _run_binary(HEX9_ASSEMBLER_BINARY, HEX10_ASSEMBLER_HEX9.encode())
  assert assembler == HEX10_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX10_ASSEMBLER_SHA256


def test_hex10_assembler_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex10-assembler'
  assembler.write_bytes(HEX10_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  part = tmp_path / 'part.hex10'
  part.write_text('.equ base, 4\n')
  sources = (
    '.equ a, b+1\n.equ b, 4\n.long a\n.equ c, .\n.org 0x400008\n.long c\n',
    f'.include "{part}"\n.equ alias, later+1\n.equ later, base\n.long alias\n',
    STAGE10_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex10(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex10_builds_a_runnable_stage10(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex10-assembler'
  assembler.write_bytes(HEX10_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  completed = subprocess.run(
    [str(assembler)], input=STAGE10_SOURCE.encode(), capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == STAGE10_BINARY
  assert completed.stdout[0xB1:0xB5] == (0x4000A6).to_bytes(4, 'little')
  assert completed.stdout[0xB5] == 0xC0
  stage = tmp_path / 'stage10'
  stage.write_bytes(completed.stdout)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex10\n'


def test_hex10_builds_the_hex11_assembler_and_linker() -> None:
  assembler = _run_binary(HEX10_ASSEMBLER_BINARY, HEX11_ASSEMBLER_HEX10.encode())
  assert assembler == HEX11_ASSEMBLER_BINARY
  assert sha256(assembler) == HEX11_ASSEMBLER_SHA256
  linker = _run_binary(HEX10_ASSEMBLER_BINARY, HEX11_LINKER_HEX10.encode())
  assert linker == HEX11_LINKER_BINARY
  assert sha256(linker) == HEX11_LINKER_SHA256


def test_hex11_flat_matches_the_python_assembler(tmp_path: Path) -> None:
  assembler = tmp_path / 'hex11-assembler'
  assembler.write_bytes(HEX11_ASSEMBLER_BINARY)
  assembler.chmod(0o755)
  sources = (
    '.equ a, b+1\n.equ b, 4\n.long a\n.equ c, .\n.org 0x400008\n.long c\n',
    STAGE11_SOURCE,
  )
  for source in sources:
    completed = subprocess.run(
      [str(assembler)], input=source.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stderr == b''
    assert completed.stdout == assemble_hex11(source)


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex11_links_multiple_objects(tmp_path: Path) -> None:
  first, second = _linked_object_sources()
  object_one = _run_binary(HEX11_ASSEMBLER_BINARY, first.encode())
  object_two = _run_binary(HEX11_ASSEMBLER_BINARY, second.encode())
  expected = link_hex11([object_one, object_two])
  linked = _run_binary(HEX11_LINKER_BINARY, object_one + object_two)
  assert linked == expected
  stage = tmp_path / 'linked'
  stage.write_bytes(linked)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex11\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex11_stage11_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage11'
  stage.write_bytes(STAGE11_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex11\n'


def test_hex11_builds_the_hex12_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX12_COMPILER_HEX11.encode())
  assert compiler == HEX12_COMPILER_BINARY
  assert sha256(compiler) == HEX12_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex12_compiler_matches_stage12(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX12_COMPILER_BINARY, STAGE12_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE12_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE12_BINARY
  stage = tmp_path / 'stage12'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex12\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex12_compiler_language_features(tmp_path: Path) -> None:
  program = b'let x = 2;\nlet y = 3;\nputchar 65 + x * y;\nputchar 10;\n'
  hex_source = _run_binary(HEX12_COMPILER_BINARY, program)
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  stage = tmp_path / 'compiled'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'G\n'
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX12_COMPILER_BINARY)
    path.chmod(0o755)
    failed = subprocess.run(
      [str(path)], input=b'putchar missing;\n', capture_output=True, check=False
    )
    assert failed.returncode != 0
    assert b'undefined variable' in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex12_stage12_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage12'
  stage.write_bytes(STAGE12_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex12\n'


def test_hex11_builds_the_hex13_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX13_COMPILER_HEX11.encode())
  assert compiler == HEX13_COMPILER_BINARY
  assert sha256(compiler) == HEX13_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex13_compiler_matches_stage13(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX13_COMPILER_BINARY, STAGE13_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE13_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE13_BINARY
  stage = tmp_path / 'stage13'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex13\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex13_control_flow_features(tmp_path: Path) -> None:
  programs = (
    (
      b'let i = 0;\nlet sum = 0;\n'
      b'while (i < 5) { sum = sum + i; i = i + 1; }\n'
      b'if (sum == 10) { putchar 89; } else { putchar 78; }\n'
      b'if (sum != 10) { putchar 33; }\n'
      b'if (sum >= 10) { putchar 10; }\n',
      b'Y\n',
    ),
    (
      b'if (3 > 5) { putchar 89; } else { putchar 78; }\nputchar 10;\n',
      b'N\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX13_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'control-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex13_stage13_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage13'
  stage.write_bytes(STAGE13_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex13\n'


def test_hex11_builds_the_hex14_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX14_COMPILER_HEX11.encode())
  assert compiler == HEX14_COMPILER_BINARY
  assert sha256(compiler) == HEX14_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex14_compiler_matches_stage14(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX14_COMPILER_BINARY, STAGE14_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE14_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE14_BINARY
  stage = tmp_path / 'stage14'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex14\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex14_functions_and_recursion(tmp_path: Path) -> None:
  programs = (
    (
      b'fn fact(n) { if (n <= 1) { return 1; } return n * fact(n - 1); }\n'
      b'fn twice(x) { let y = x * 2; return y; }\n'
      b'fn plus(a, b) { return a + b; }\n'
      b'putchar 48 + fact(3);\nputchar 10;\n'
      b'putchar plus(twice(20), 1);\nputchar 10;\n',
      b'6\n)\n',
    ),
    (
      b'fn first(x) { return second(x) + 1; }\n'
      b'fn second(y) { return y * 2; }\n'
      b'putchar 50 + first(4);\nputchar 10;\n',
      b';\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX14_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'functions-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX14_COMPILER_BINARY)
    path.chmod(0o755)
    failed = subprocess.run(
      [str(path)], input=b'putchar nope();\n', capture_output=True, check=False
    )
    assert failed.returncode != 0
    assert b'undefined function' in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex14_stage14_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage14'
  stage.write_bytes(STAGE14_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex14\n'


def test_hex11_builds_the_hex15_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX15_COMPILER_HEX11.encode())
  assert compiler == HEX15_COMPILER_BINARY
  assert sha256(compiler) == HEX15_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex15_compiler_matches_stage15(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX15_COMPILER_BINARY, STAGE15_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE15_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE15_BINARY
  stage = tmp_path / 'stage15'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex15\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex15_strings_and_arrays(tmp_path: Path) -> None:
  programs = (
    (
      b'let s = "Hi";\n' b'putchar s[0];\nputchar s[1];\nputchar 10;\n',
      b'Hi\n',
    ),
    (
      b'let a = [65, 66, 67];\n'
      b'putchar a[1];\na[1] = 90;\nputchar a[1];\nputchar 10;\n',
      b'BZ\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX15_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'data-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX15_COMPILER_BINARY)
    path.chmod(0o755)
    failed = subprocess.run(
      [str(path)], input=b'let a = [300];\n', capture_output=True, check=False
    )
    assert failed.returncode != 0
    assert b'array elements must be bytes' in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex15_stage15_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage15'
  stage.write_bytes(STAGE15_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex15\n'


def test_hex11_builds_the_hex16_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX16_COMPILER_HEX11.encode())
  assert compiler == HEX16_COMPILER_BINARY
  assert sha256(compiler) == HEX16_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex16_compiler_matches_stage16(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX16_COMPILER_BINARY, STAGE16_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE16_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE16_BINARY
  stage = tmp_path / 'stage16'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex16\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex16_word_arrays_and_pointers(tmp_path: Path) -> None:
  programs = (
    (
      b'let w = word[65, 66, 67];\n'
      b'putchar w[1];\nw[1] = 90;\nputchar w[1];\nputchar 10;\n',
      b'BZ\n',
    ),
    (
      b'let b = [65, 66, 67];\nlet p = b + 1;\n'
      b'putchar p[0];\nlet q = p + 1;\nputchar q[0];\n'
      b'let w = word[65, 66, 67];\nlet r = w + 1;\n'
      b'putchar r[0];\nputchar 10;\n',
      b'BCB\n',
    ),
    (
      b'fn first(raw) { let p = bytes(raw); return p[0]; }\n'
      b'let s = "Hi";\nputchar first(s);\nputchar 10;\n',
      b'H\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX16_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'words-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  errors = (
    (b'let b = [1];\nlet c = [2];\nlet d = b + c;\n', b'invalid pointer arithmetic'),
    (b'let b = [1];\nb = 5;\n', b'type mismatch'),
    (b'let x = 5;\nputchar x[0];\n', b'cannot index an integer'),
    (b'let b = [1];\nputchar b;\n', b'putchar needs an integer'),
  )
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX16_COMPILER_BINARY)
    path.chmod(0o755)
    for program, message in errors:
      failed = subprocess.run(
        [str(path)], input=program, capture_output=True, check=False
      )
      assert failed.returncode != 0
      assert message in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex16_stage16_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage16'
  stage.write_bytes(STAGE16_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex16\n'


def test_hex11_builds_the_hex17_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX17_COMPILER_HEX11.encode())
  assert compiler == HEX17_COMPILER_BINARY
  assert sha256(compiler) == HEX17_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex17_compiler_matches_stage17(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX17_COMPILER_BINARY, STAGE17_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE17_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE17_BINARY
  stage = tmp_path / 'stage17'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex17\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex17_typed_signatures_and_structs(tmp_path: Path) -> None:
  programs = (
    (
      b'fn first(s: ptr8) -> int { return s[0]; }\n'
      b'fn nth(s: ptr8, n: int) -> ptr8 { return s + n; }\n'
      b'let text = "hex17\n";\n'
      b'putchar first(text);\nputchar first(nth(text, 3));\nputchar 10;\n',
      b'h1\n',
    ),
    (
      b'struct Pair { a: int; b: int; }\n'
      b'let p = Pair { a: 65, b: 66 };\n'
      b'putchar p.a;\np.b = 90;\nputchar p.b;\nputchar 10;\n',
      b'AZ\n',
    ),
    (
      b'struct Pair { a: int; b: int; }\n'
      b'fn geta(p: Pair) -> int { return p.a; }\n'
      b'fn make() -> Pair { return Pair { a: 66, b: 67 }; }\n'
      b'let p = make();\nputchar geta(p);\nputchar 10;\n',
      b'B\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX17_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'typed-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  errors = (
    (b'fn f(x: ptr8) -> int { return x[0]; }\nf(5);\n', b'argument type mismatch'),
    (b'fn f() -> ptr8 { return 5; }\n', b'return type mismatch'),
    (b'let x = 5;\nputchar x.a;\n', b'field access on non-struct'),
    (b'struct P { a: int; }\nlet p = P { b: 1 };\n', b'unknown field'),
    (b'fn f(x: nope) -> int { return 0; }\n', b'unknown type'),
    (
      b'fn f() -> int { return g(); }\nfn g() -> ptr8 { return bytes(0); }\n',
      b'forward call requires int return',
    ),
  )
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX17_COMPILER_BINARY)
    path.chmod(0o755)
    for program, message in errors:
      failed = subprocess.run(
        [str(path)], input=program, capture_output=True, check=False
      )
      assert failed.returncode != 0
      assert message in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex17_stage17_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage17'
  stage.write_bytes(STAGE17_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex17\n'


def test_hex11_builds_the_hex18_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX18_COMPILER_HEX11.encode())
  assert compiler == HEX18_COMPILER_BINARY
  assert sha256(compiler) == HEX18_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex18_compiler_matches_stage18(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX18_COMPILER_BINARY, STAGE18_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE18_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE18_BINARY
  stage = tmp_path / 'stage18'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex18\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex18_nested_structs_and_arrays(tmp_path: Path) -> None:
  programs = (
    (
      b'struct Inner { a: int; b: int; }\n'
      b'struct Outer { inner: Inner; n: int; }\n'
      b'let o = Outer { inner: Inner { a: 65, b: 66 }, n: 67 };\n'
      b'putchar o.inner.a;\nputchar o.inner.b;\nputchar o.n;\nputchar 10;\n',
      b'ABC\n',
    ),
    (
      b'struct Pair { a: int; b: int; }\n'
      b'let ps = [Pair { a: 65, b: 66 }, Pair { a: 67, b: 68 }];\n'
      b'putchar ps[1].a;\nlet q = ps + 1;\nq.b = 90;\n'
      b'putchar q.b;\nputchar q.a;\nputchar 10;\n',
      b'CZC\n',
    ),
    (
      b'struct Inner { a: int; b: int; }\n'
      b'struct Outer { inner: Inner; n: int; }\n'
      b'fn inner(p: Outer) -> Inner { return p.inner; }\n'
      b'let o = Outer { inner: Inner { a: 65, b: 66 }, n: 67 };\n'
      b'let i = inner(o);\nputchar i.b;\nputchar 10;\n',
      b'B\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX18_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'nested-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  errors = (
    (
      b'struct A { a: int; }\nstruct B { b: int; }\n'
      b'let x = [A { a: 1 }, B { b: 2 }];\n',
      b'mixed struct array',
    ),
    (
      b'struct I { a: int; }\nstruct O { i: I; }\n'
      b'let o = O { i: I { a: 1 } };\no.i = I { a: 2 };\n',
      b'cannot assign an inline struct field',
    ),
    (
      b'struct I { a: int; }\nstruct J { b: int; }\nstruct O { i: I; }\n'
      b'let o = O { i: J { b: 1 } };\n',
      b'nested struct type mismatch',
    ),
    (
      b'struct I { a: int; }\nstruct O { i: I; }\n' b'let o = O { i: I { b: 1 } };\n',
      b'unknown field',
    ),
  )
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX18_COMPILER_BINARY)
    path.chmod(0o755)
    for program, message in errors:
      failed = subprocess.run(
        [str(path)], input=program, capture_output=True, check=False
      )
      assert failed.returncode != 0
      assert message in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex18_stage18_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage18'
  stage.write_bytes(STAGE18_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex18\n'


def test_hex11_builds_the_hex19_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX19_COMPILER_HEX11.encode())
  assert compiler == HEX19_COMPILER_BINARY
  assert sha256(compiler) == HEX19_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex19_compiler_matches_stage19(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX19_COMPILER_BINARY, STAGE19_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE19_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE19_BINARY
  stage = tmp_path / 'stage19'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex19\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex19_allocator_and_buffers(tmp_path: Path) -> None:
  programs = (
    (
      b'let p = alloc(6);\n'
      b'p[0] = 104;\np[1] = 101;\np[2] = 120;\np[3] = 49;\n'
      b'p[4] = 57;\np[5] = 10;\n'
      b'let i = 0;\nwhile (i < 6) { putchar p[i]; i = i + 1; }\n',
      b'hex19\n',
    ),
    (
      b'let a = alloc(4);\nlet b = alloc(4);\n'
      b'a[0] = 65;\nb[0] = 66;\nputchar a[0];\nputchar b[0];\nputchar 10;\n'
      b'let z = alloc(1);\nputchar z[0] + 65;\nputchar 10;\n'
      b'free(a);\nputchar a[0];\nputchar 10;\n',
      b'AB\nA\nA\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX19_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'alloc-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX19_COMPILER_BINARY)
    path.chmod(0o755)
    hex_source = _run_binary(
      HEX19_COMPILER_BINARY, b'let p = alloc(2000000);\nputchar 65;\n'
    )
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / 'overflow'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    failed = subprocess.run([str(stage)], capture_output=True, check=False)
    assert failed.returncode == 1
    bad = subprocess.run(
      [str(path)], input=b'free(5);\n', capture_output=True, check=False
    )
    assert bad.returncode != 0
    assert b'free needs a pointer' in bad.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex19_stage19_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage19'
  stage.write_bytes(STAGE19_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex19\n'


def test_hex11_builds_the_hex20_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX20_COMPILER_HEX11.encode())
  assert compiler == HEX20_COMPILER_BINARY
  assert sha256(compiler) == HEX20_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex20_compiler_matches_stage20(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX20_COMPILER_BINARY, STAGE20_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE20_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE20_BINARY
  stage = tmp_path / 'stage20'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex20\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex20_scopes_and_free_list(tmp_path: Path) -> None:
  programs = (
    (
      b'let x = 65;\nif (1) { let x = 66; putchar x; }\n' b'putchar x;\nputchar 10;\n',
      b'BA\n',
    ),
    (
      b'let x = 65;\nif (1) { let x = 66; x = 67; putchar x; }\n'
      b'putchar x;\nputchar 10;\n',
      b'CA\n',
    ),
    (
      b'let a = alloc(8);\nlet b = alloc(8);\na[0] = 65;\nb[0] = 66;\n'
      b'free(a);\nfree(b);\nlet c = alloc(8);\nputchar c[0];\n'
      b'let d = alloc(100);\nfree(d);\nlet e = alloc(8);\ne[0] = 67;\n'
      b'putchar e[0];\nputchar 10;\n',
      b'BC\n',
    ),
    (
      b'let a = alloc(800000);\nfree(a);\nlet b = alloc(800000);\n'
      b'putchar 65;\nputchar 10;\n',
      b'A\n',
    ),
    (
      b'let p = alloc(1);\nputchar p[0] + 65;\nputchar 10;\n',
      b'A\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX20_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'scope-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX20_COMPILER_BINARY)
    path.chmod(0o755)
    bad = subprocess.run(
      [str(path)], input=b'let x = 1;\nlet x = 2;\n', capture_output=True, check=False
    )
    assert bad.returncode != 0
    assert b'duplicate variable in scope' in bad.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex20_stage20_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage20'
  stage.write_bytes(STAGE20_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex20\n'


def test_hex11_builds_the_hex21_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX21_COMPILER_HEX11.encode())
  assert compiler == HEX21_COMPILER_BINARY
  assert sha256(compiler) == HEX21_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex21_compiler_matches_stage21(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX21_COMPILER_BINARY, STAGE21_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE21_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE21_BINARY
  stage = tmp_path / 'stage21'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex21\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex21_pointer_equality_and_split_coalesce(tmp_path: Path) -> None:
  programs = (
    (
      b'let a = alloc(8);\nlet b = alloc(8);\n'
      b'if (a == b) { putchar 88; } else { putchar 78; }\n'
      b'free(a);\nlet c = alloc(8);\n'
      b'if (a == c) { putchar 89; } else { putchar 78; }\n'
      b'if (a != 0) { putchar 33; }\nputchar 10;\n',
      b'NY!\n',
    ),
    (
      b'let a = alloc(800000);\nfree(a);\nlet b = alloc(8);\n'
      b'let c = alloc(700000);\nputchar 65;\nputchar 10;\n',
      b'A\n',
    ),
    (
      b'let a = alloc(800000);\nfree(a);\nlet b = alloc(8);\n'
      b'let c = alloc(700000);\nfree(b);\nfree(c);\n'
      b'let d = alloc(799000);\nputchar 66;\nputchar 10;\n',
      b'B\n',
    ),
    (
      b'let a = alloc(64);\na[0] = 65;\na[63] = 66;\nfree(a);\n'
      b'let b = alloc(32);\nlet c = alloc(8);\nb[0] = 67;\nc[0] = 68;\n'
      b'putchar a[0];\nputchar b[0];\nputchar c[0];\nputchar 10;\n',
      b'CCD\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX21_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'heap-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX21_COMPILER_BINARY)
    path.chmod(0o755)
    bad = subprocess.run(
      [str(path)],
      input=b'let a = [1];\nlet w = word[1];\nif (a == w) { putchar 65; }\n',
      capture_output=True,
      check=False,
    )
    assert bad.returncode != 0
    assert b'pointer type mismatch' in bad.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex21_stage21_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage21'
  stage.write_bytes(STAGE21_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex21\n'


def test_hex11_builds_the_hex22_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX22_COMPILER_HEX11.encode())
  assert compiler == HEX22_COMPILER_BINARY
  assert sha256(compiler) == HEX22_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex22_compiler_matches_stage22(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX22_COMPILER_BINARY, STAGE22_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE22_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE22_BINARY
  stage = tmp_path / 'stage22'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex22\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex22_function_pointers(tmp_path: Path) -> None:
  programs = (
    (
      b'fn f_h(v) -> int { return 104 + v; }\n'
      b'let p = f_h;\nputchar p(0);\nputchar 10;\n',
      b'h\n',
    ),
    (
      b'fn f_h(v) -> int { return 104 + v; }\n'
      b'fn apply(f: fnptr, v: int) -> int { return f(v); }\n'
      b'let p = f_h;\nputchar apply(p, 0);\n'
      b'if (p == f_h) { putchar 33; }\nputchar 10;\n',
      b'h!\n',
    ),
    (
      b'struct S { f: fnptr; n: int; }\n'
      b'fn f_h(v) -> int { return 104 + v; }\n'
      b'let s = S { f: 0, n: 7 };\ns.f = f_h;\nlet q = s.f;\n'
      b'putchar q(s.n - 7);\nputchar 10;\n',
      b'h\n',
    ),
    (
      b'fn get() -> fnptr { return later; }\n'
      b'fn later(v) -> int { return 65 + v; }\n'
      b'let p = get();\nputchar p(0);\nputchar 10;\n',
      b'A\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX22_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'fnptr-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  errors = (
    (b'let x = 5;\nx(1);\n', b'called value is not a function pointer'),
    (
      b'fn f(v) -> int { return v; }\nlet p = f;\nlet x = p + 1;\n',
      b'cannot use function pointers in arithmetic',
    ),
    (
      b'fn f(v) -> int { return v; }\nlet y = 5;\ny = f;\n',
      b'type mismatch',
    ),
    (
      b'fn f(v) -> int { return v; }\nlet p = f;\nputchar p[0];\n',
      b'cannot index a function pointer',
    ),
  )
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX22_COMPILER_BINARY)
    path.chmod(0o755)
    for program, message in errors:
      failed = subprocess.run(
        [str(path)], input=program, capture_output=True, check=False
      )
      assert failed.returncode != 0
      assert message in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex22_stage22_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage22'
  stage.write_bytes(STAGE22_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex22\n'


def test_hex11_builds_the_hex23_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX23_COMPILER_HEX11.encode())
  assert compiler == HEX23_COMPILER_BINARY
  assert sha256(compiler) == HEX23_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex23_compiler_matches_stage23(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX23_COMPILER_BINARY, STAGE23_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE23_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE23_BINARY
  stage = tmp_path / 'stage23'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex23\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex23_standard_library(tmp_path: Path) -> None:
  programs = (
    (
      b'putchar 48 + strlen("hello");\nputchar 10;\n',
      b'5\n',
    ),
    (
      b'if (strcmp("abc", "abc") == 0) { putchar 89; } else { putchar 78; }\n'
      b'if (strcmp("abc", "abd") < 0) { putchar 89; } else { putchar 78; }\n'
      b'putchar 10;\nlet b = alloc(8);\nstrcpy(b, "hi");\nputs b;\n'
      b'putchar 10;\n',
      b'YY\nhi\n',
    ),
    (
      b'print_int(0);\nputchar 32;\nprint_int(7);\nputchar 32;\n'
      b'print_int(42);\nputchar 32;\nprint_int(123);\nputchar 32;\n'
      b'print_int(0 - 45);\nputchar 10;\n',
      b'0 7 42 123 -45\n',
    ),
    (
      b'print_int(1000);\nputchar 32;\nprint_int(0 - 7);\nputchar 10;\n',
      b'1000 -7\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX23_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'stdlib-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX23_COMPILER_BINARY)
    path.chmod(0o755)
    bad = subprocess.run(
      [str(path)],
      input=b'fn strlen(s: ptr8) -> int { return 0; }\n',
      capture_output=True,
      check=False,
    )
    assert bad.returncode != 0
    assert b'duplicate function' in bad.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex23_stage23_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage23'
  stage.write_bytes(STAGE23_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex23\n'


def test_hex11_builds_the_hex24_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX24_COMPILER_HEX11.encode())
  assert compiler == HEX24_COMPILER_BINARY
  assert sha256(compiler) == HEX24_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex24_compiler_matches_stage24(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX24_COMPILER_BINARY, STAGE24_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE24_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE24_BINARY
  stage = tmp_path / 'stage24'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex24\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex24_printf_and_write(tmp_path: Path) -> None:
  programs = (
    (
      b'printf3("%s%d%c", "hex", 24, 10);\n',
      b'hex24\n',
    ),
    (
      b'printf3("%s=%d%c", "x", 42, 10);\n'
      b'printf1("%d", 0 - 45);\nputchar 10;\n'
      b'printf2("%c%c", 104, 105);\nputchar 10;\n',
      b'x=42\n-45\nhi\n',
    ),
    (
      b'write("ABC", 3);\nputchar 10;\n'
      b'putchar 48 + printf2("%c%c", 104, 105);\nputchar 10;\n',
      b'ABC\nhi2\n',
    ),
    (
      b'printf3("100%%%c", 10, 0, 0);\n',
      b'100%\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX24_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'printf-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex24_stage24_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage24'
  stage.write_bytes(STAGE24_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex24\n'


def test_hex11_builds_the_hex25_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX25_COMPILER_HEX11.encode())
  assert compiler == HEX25_COMPILER_BINARY
  assert sha256(compiler) == HEX25_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex25_compiler_matches_stage25(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX25_COMPILER_BINARY, STAGE25_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE25_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE25_BINARY
  stage = tmp_path / 'stage25'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex25\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex25_constants_and_includes(tmp_path: Path) -> None:
  inner = tmp_path / 'inner.sods'
  inner.write_text('const INNER = 66;\n', encoding='utf-8')
  outer = tmp_path / 'outer.sods'
  outer.write_text(
    f'include "{inner}"\nfn inner_value() -> int {{ return INNER; }}\n',
    encoding='utf-8',
  )
  programs = (
    (
      b'const A = 2;\nconst B = A * 3 + 1;\n' b'putchar 48 + A + B;\nputchar 10;\n',
      b'9\n',
    ),
    (
      b'const C = 65;\nfn get() -> int { return C; }\n'
      b'putchar get();\nputchar 10;\n',
      b'A\n',
    ),
    (
      f'include "{outer}"\nputchar inner_value();\nputchar 10;\n'.encode(),
      b'B\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX25_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'const-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  errors = (
    (b'include "/nonexistent/sods/file.sods"\n', b'cannot open include'),
    (b'const X = 1;\nconst X = 2;\n', b'duplicate constant'),
  )
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX25_COMPILER_BINARY)
    path.chmod(0o755)
    for program, message in errors:
      failed = subprocess.run(
        [str(path)], input=program, capture_output=True, check=False
      )
      assert failed.returncode != 0
      assert message in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex25_stage25_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage25'
  stage.write_bytes(STAGE25_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex25\n'


def test_hex11_builds_the_hex26_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX26_COMPILER_HEX11.encode())
  assert compiler == HEX26_COMPILER_BINARY
  assert sha256(compiler) == HEX26_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex26_compiler_matches_stage26(tmp_path: Path) -> None:
  hex_source = _run_binary(HEX26_COMPILER_BINARY, STAGE26_PROGRAM_SOURCE.encode())
  assert hex_source == STAGE26_SOURCE.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == STAGE26_BINARY
  stage = tmp_path / 'stage26'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex26\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex26_globals(tmp_path: Path) -> None:
  programs = (
    (
      b'global counter = 0;\n'
      b'fn bump() -> int { counter = counter + 1; return counter; }\n'
      b'bump();\nbump();\nputchar 48 + counter;\n'
      b'counter = 65;\nputchar counter;\nputchar 10;\n',
      b'2A\n',
    ),
    (
      b'global state = 0;\n'
      b'fn set(p: ptr8) -> int { state = p; return 0; }\n'
      b'let s = "hi";\nset(s);\nlet q = bytes(state);\n'
      b'puts q;\nputchar 10;\n',
      b'hi\n',
    ),
    (
      b'global pos = 0;\nlet s = "loop";\n'
      b'while (s[pos] != 0) { putchar s[pos]; pos = pos + 1; }\n'
      b'putchar 10;\n',
      b'loop\n',
    ),
  )
  for index, (program, expected) in enumerate(programs):
    hex_source = _run_binary(HEX26_COMPILER_BINARY, program)
    binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
    stage = tmp_path / f'global-{index}'
    stage.write_bytes(binary)
    stage.chmod(0o755)
    run = subprocess.run([str(stage)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == expected
  errors = (
    (b'global x = 1;\nglobal x = 2;\n', b'duplicate global'),
    (b'const x = 1;\nglobal x = 2;\n', b'duplicate global'),
  )
  with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'compiler'
    path.write_bytes(HEX26_COMPILER_BINARY)
    path.chmod(0o755)
    for program, message in errors:
      failed = subprocess.run(
        [str(path)], input=program, capture_output=True, check=False
      )
      assert failed.returncode != 0
      assert message in failed.stderr


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex26_stage26_runs(tmp_path: Path) -> None:
  stage = tmp_path / 'stage26'
  stage.write_bytes(STAGE26_BINARY)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'hex26\n'


def test_hex11_builds_the_hex27_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX27_COMPILER_HEX11.encode())
  assert compiler == HEX27_COMPILER_BINARY
  assert sha256(compiler) == HEX27_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex27_rebuilds_the_self_hosted_tokenizer(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex27_tokenizer.sods').read_bytes()
  hex_source = _run_binary(HEX27_COMPILER_BINARY, source)
  assert hex_source == HEX27_TOKENIZER_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX27_TOKENIZER_BINARY
  path = tmp_path / 'tokenizer'
  path.write_bytes(binary)
  path.chmod(0o755)
  fixtures = (
    'let x = 42;\n',
    'if (a <= b) { x = x + 1; }\n',
    'fn f(a: ptr8) -> int { return a[0]; }\n',
    'let s = "hi\\n";\n',
    'a != b -> c;\n',
    'x = 0x10;\n',
  )
  for index, fixture in enumerate(fixtures):
    completed = subprocess.run(
      [str(path)], input=fixture.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stdout.decode() == _tokens(fixture), f'fixture {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex27_tokenizer_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'tokenizer'
  path.write_bytes(HEX27_TOKENIZER_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)], input=b'let x = 42;\n', capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == b'id let\nid x\nop =\nnum 42\nop ;\neof\n'


def test_hex11_builds_the_hex28_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX28_COMPILER_HEX11.encode())
  assert compiler == HEX28_COMPILER_BINARY
  assert sha256(compiler) == HEX28_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex28_rebuilds_the_self_hosted_parser(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex28_parser.sods').read_bytes()
  hex_source = _run_binary(HEX28_COMPILER_BINARY, source)
  assert hex_source == HEX28_PARSER_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX28_PARSER_BINARY
  path = tmp_path / 'parser'
  path.write_bytes(binary)
  path.chmod(0o755)
  fixtures = (
    'let x = 1 + 2 * 3;\n',
    'putchar f(1, 2);\n',
    'fn add(a, b) -> int { return a + b; }\n',
    'if (a < b) { x = 1; } else { x = 2; }\n',
    'while (x < 10) { x = x + 1; }\n',
    'fn f(p: ptr8) -> int { return p; }\n',
    'fn f() -> int { return 0; }\nputchar f();\n',
  )
  for index, fixture in enumerate(fixtures):
    completed = subprocess.run(
      [str(path)], input=fixture.encode(), capture_output=True, check=False
    )
    assert completed.returncode == 0
    assert completed.stdout.decode() == _ast(fixture), f'fixture {index}'
  expected = '(program (let x (bin + (num 1) (bin * (num 2) (num 3)))))'
  completed = subprocess.run(
    [str(path)], input=b'let x = 1 + 2 * 3;\n', capture_output=True, check=False
  )
  assert completed.stdout.decode() == expected


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex28_parser_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'parser'
  path.write_bytes(HEX28_PARSER_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'fn add(a, b) -> int { return a + b; }\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  assert completed.stdout.decode() == (
    '(program (fn add (params (param a int) (param b int)) (ret int) '
    '(block (return (bin + (id a) (id b))))))'
  )


def test_hex11_builds_the_hex29_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX29_COMPILER_HEX11.encode())
  assert compiler == HEX29_COMPILER_BINARY
  assert sha256(compiler) == HEX29_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex29_rebuilds_the_self_hosted_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex29_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX29_COMPILER_BINARY, source)
  assert hex_source == HEX29_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX29_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'let x = 65;\nputchar x + 1;\n', b'B', 0),
    (b'let x = 1;\nx = x + 1;\nputchar 48 + x;\n', b'2', 0),
    (b'putchar 1 + 2 * 3 + 48;\n', b'7', 0),
    (b'putchar 48 + 100 / 20;\nputchar 48 + 17 % 5;\n', b'52', 0),
    (b'putchar 65;\nexit 7;\n', b'A', 7),
  )
  for index, (fixture, expected, expected_status) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX29_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'fixture-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == expected_status, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex29_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX29_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'putchar 48 + 100 / 20;\nputchar 48 + 17 % 5;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'52'


def test_hex11_builds_the_hex30_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX30_COMPILER_HEX11.encode())
  assert compiler == HEX30_COMPILER_BINARY
  assert sha256(compiler) == HEX30_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex30_rebuilds_the_function_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex30_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX30_COMPILER_BINARY, source)
  assert hex_source == HEX30_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX30_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'fn f() -> int { return 65; }\nputchar f();\n', b'A', 0),
    (
      b'fn add(a, b) -> int { return a + b; }\n' b'putchar 48 + add(2, 3);\n',
      b'5',
      0,
    ),
    (
      b'fn sq(x) -> int { return x * x; }\nputchar 48 + sq(3);\n',
      b'9',
      0,
    ),
    (
      b'fn inc(x) -> int { return x + 1; }\n'
      b'fn twice(x) -> int { return inc(inc(x)); }\n'
      b'putchar 48 + twice(3);\n',
      b'5',
      0,
    ),
    (
      b'fn f(x) -> int { let y = x + 1; return y * 2; }\n' b'putchar 48 + f(3);\n',
      b'8',
      0,
    ),
  )
  for index, (fixture, expected, expected_status) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX30_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'function-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == expected_status, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex30_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX30_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'fn add(a, b) -> int { return a + b; }\nputchar 48 + add(2, 3);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'5'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex31_rebuilds_the_control_flow_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex31_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX30_COMPILER_BINARY, source)
  assert hex_source == HEX31_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX31_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'let x = 5;\nif (x < 10) { putchar 65; } else { putchar 66; }\n'
      b'putchar 10;\n',
      b'A\n',
    ),
    (
      b'let i = 0;\nwhile (i < 3) { putchar 65 + i; i = i + 1; }\n' b'putchar 10;\n',
      b'ABC\n',
    ),
    (
      b'fn max(a, b) -> int { if (a > b) { return a; } return b; }\n'
      b'putchar 48 + max(3, 5);\nputchar 48 + max(7, 2);\n',
      b'57',
    ),
    (
      b'fn sum(n) -> int { let s = 0; let i = 1;\n'
      b'while (i <= n) { s = s + i; i = i + 1; }\nreturn s; }\n'
      b'putchar 48 + sum(3);\n',
      b'6',
    ),
    (
      b'let a = 3;\nlet b = 5;\n'
      b'if (a == b) { putchar 65; } else { putchar 66; }\n'
      b'if (a != b) { putchar 65; } else { putchar 66; }\n'
      b'if (a <= b) { putchar 65; } else { putchar 66; }\n'
      b'if (a >= b) { putchar 65; } else { putchar 66; }\n'
      b'if (a > b) { putchar 65; } else { putchar 66; }\n'
      b'if (a < b) { putchar 65; } else { putchar 66; }\n'
      b'putchar 10;\n',
      b'BAABBA\n',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX30_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'control-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex31_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX31_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let i = 0;\nwhile (i < 3) { putchar 65 + i; i = i + 1; }\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'ABC'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex32_rebuilds_the_string_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex32_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX30_COMPILER_BINARY, source)
  assert hex_source == HEX32_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX32_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'puts "hello";\n', b'hello'),
    (b'let s = "abc";\nputchar s[1];\n', b'b'),
    (b'let s = "abc";\nlet i = 2;\nputchar s[i];\n', b'c'),
    (b'let s = "abc";\ns[1] = 90;\nputs s;\n', b'aZc'),
    (
      b'fn first(p: ptr8) -> int { return p[0]; }\n' b'putchar first("hi");\n',
      b'h',
    ),
    (b'puts "a\\nb";\n', b'a\nb'),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX30_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'string-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex32_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX32_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let s = "abc";\ns[1] = 90;\nputs s;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'aZc'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex33_rebuilds_the_heap_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex33_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX30_COMPILER_BINARY, source)
  assert hex_source == HEX33_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX33_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'let p = alloc(1);\nputchar p[0] + 65;\n', b'A', 0),
    (
      b'let p = alloc(4);\np[0] = 65;\nlet q = p + 1;\n'
      b'q[0] = 66;\np[2] = 10;\nputs p;\n',
      b'AB\n',
      0,
    ),
    (
      b'let a = alloc(2);\nlet b = alloc(2);\na[0] = 65;\nb[0] = 66;\n'
      b'putchar a[0];\nputchar b[0];\n',
      b'AB',
      0,
    ),
    (
      b'let p = alloc(2);\np[0] = 65;\nfree(p);\nputchar p[0];\n',
      b'A',
      0,
    ),
    (b'let p = alloc(2000000);\nputchar 65;\n', b'', 1),
  )
  for index, (fixture, expected, status) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX30_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'heap-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == status, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex33_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX33_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let p = alloc(4);\np[0] = 65;\np[1] = 66;\np[2] = 10;\nputs p;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'AB\n'


def test_hex11_builds_the_hex34_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX34_COMPILER_HEX11.encode())
  assert compiler == HEX34_COMPILER_BINARY
  assert sha256(compiler) == HEX34_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex34_rebuilds_the_struct_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex34_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX34_COMPILER_BINARY, source)
  assert hex_source == HEX34_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX34_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'struct Pair { a: int; b: int; }\n'
      b'let p = Pair { a: 65, b: 66 };\nputchar p.a;\nputchar p.b;\n',
      b'AB',
    ),
    (
      b'struct Pair { a: int; b: int; }\n'
      b'let p = Pair { a: 65, b: 66 };\np.a = 90;\n'
      b'putchar p.a;\nputchar p.b;\n',
      b'ZB',
    ),
    (
      b'struct Pair { a: int; b: int; }\n'
      b'fn first(p: Pair) -> int { return p.a; }\n'
      b'let q = Pair { a: 65, b: 66 };\nputchar first(q);\n',
      b'A',
    ),
    (
      b'struct P { x: int; y: int; }\nstruct Q { n: int; m: int; }\n'
      b'let p = P { x: 65, y: 66 };\nlet q = Q { n: 67, m: 68 };\n'
      b'putchar p.x;\nputchar q.m;\n',
      b'AD',
    ),
    (
      b'struct P { a: int; b: int; c: int; }\n'
      b'let p = P { a: 65, b: 66, c: 67 };\nputchar p.c;\n',
      b'C',
    ),
    (
      b'struct P { a: int; }\n'
      b'fn make() -> P { return P { a: 65 }; }\n'
      b'let p = make();\nputchar p.a;\n',
      b'A',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX34_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'struct-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex34_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX34_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'struct P { a: int; b: int; }\n'
    b'let p = P { a: 65, b: 66 };\np.b = 90;\nputchar p.a;\nputchar p.b;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'AZ'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex35_rebuilds_the_global_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex35_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX34_COMPILER_BINARY, source)
  assert hex_source == HEX35_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX35_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'global g = 0;\n' b'putchar 65;\ng = 66;\nputchar g;\n',
      b'AB',
    ),
    (b'global n = 65;\nputchar n;\n', b'A'),
    (b'const K = 65;\nputchar K;\n', b'A'),
    (
      b'const K = 2;\nlet p = alloc(K * 4);\np[0] = 65;\np[1] = 10;\n' b'puts p;\n',
      b'A\n',
    ),
    (b'const K = 65;\nglobal g = K;\nputchar g;\n', b'A'),
    (
      b'global a = 1;\nglobal b = 2;\nputchar 64 + a + b;\n',
      b'C',
    ),
    (
      b'const K = 3;\nglobal g = 0;\n'
      b'fn add() -> int { g = g + K; return g; }\n'
      b'add();\nadd();\nputchar 64 + g;\n',
      b'F',
    ),
    (
      b'global count = 0;\n'
      b'fn bump() -> int { count = count + 1; return count; }\n'
      b'bump();\nbump();\nputchar 64 + count;\n',
      b'B',
    ),
    (
      b'global g = 0;\nlet p = alloc(8);\np[0] = 65;\n' b'g = p[0] + 1;\nputchar g;\n',
      b'B',
    ),
    (
      b'struct Pair { a: int; b: int; }\n'
      b'let p = Pair { a: 65, b: 66 };\np.a = 90;\n'
      b'putchar p.a;\nputchar p.b;\n',
      b'ZB',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX34_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'global-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex35_codegen_handles_many_globals(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX35_CODEGEN_BINARY)
  path.chmod(0o755)
  lines = [f'global g{i} = {i};' for i in range(20)]
  for _ in range(5):
    for j in range(20):
      lines.append(f'g{j} = g{j} + 1;')
  lines.append('putchar 64 + g19;')
  source = ('\n'.join(lines) + '\n').encode()
  completed = subprocess.run(
    [str(path)], input=source, capture_output=True, check=False
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'X'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex35_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX35_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'global g = 0;\nfn bump() -> int { g = g + 1; return g; }\n'
    b'bump();\nbump();\nputchar 64 + g;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'B'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex36_rebuilds_the_forward_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex36_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX34_COMPILER_BINARY, source)
  assert hex_source == HEX36_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX36_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'fn f(n: int) -> int;\n'
      b'fn f(n: int) -> int { if (n <= 0) { return 0; } '
      b'return f(n - 1) + 1; }\nputchar 64 + f(3);\n',
      b'C',
    ),
    (
      b'fn odd(n: int) -> int;\n'
      b'fn even(n: int) -> int { if (n == 0) { return 1; } '
      b'return odd(n - 1); }\n'
      b'fn odd(n: int) -> int { if (n == 0) { return 0; } '
      b'return even(n - 1); }\nputchar 64 + even(4);\n',
      b'A',
    ),
    (
      b'fn bump() -> int { return 1; }\n' b'bump();\nbump();\nputchar 65;\n',
      b'A',
    ),
    (
      b'fn add(a: int, b: int) -> int { return a + b; }\n' b'putchar 64 + add(1, 2);\n',
      b'C',
    ),
    (
      b'let x = 1;\nlet y = 2;\nlet z = 3;\nlet a = 4;\nlet b = 5;\n'
      b'let c = 6;\nlet d = 7;\nlet e = 8;\nlet g = 9;\nlet h = 10;\n'
      b'putchar 64 + x + y + z + a + b + c + d + e + g + h;\n',
      b'w',
    ),
    (
      b'global g = 0;\n'
      b'fn bump() -> int { g = g + 1; return g; }\n'
      b'bump();\nbump();\nputchar 64 + g;\n',
      b'B',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX34_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'forward-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex36_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX36_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'fn odd(n: int) -> int;\n'
    b'fn even(n: int) -> int { if (n == 0) { return 1; } '
    b'return odd(n - 1); }\n'
    b'fn odd(n: int) -> int { if (n == 0) { return 0; } '
    b'return even(n - 1); }\nputchar 64 + even(4);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'A'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex37_rebuilds_the_builtin_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex37_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX34_COMPILER_BINARY, source)
  assert hex_source == HEX37_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX37_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'let p = "hello";\nputchar 64 + strlen(p);\n', b'E', b''),
    (b'let p = "hello";\nputchar 64 + strlen("abc");\n', b'C', b''),
    (b'let p = bytes("A");\nputchar p[0];\n', b'A', b''),
    (
      b'let buf = alloc(8);\nlet n = read(buf, 3);\nbuf[n] = 10;\n' b'puts buf;\n',
      b'xyz\n',
      b'xyz',
    ),
  )
  for index, (fixture, expected, stdin) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX34_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'builtin-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run(
        [str(path)], input=stdin, capture_output=True, check=False
      )
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex37_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex37_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX37_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2
  stage3_path = tmp_path / 'stage3'
  stage3_path.write_bytes(stage3)
  stage3_path.chmod(0o755)
  fixture = (
    b'fn odd(n: int) -> int;\n'
    b'fn even(n: int) -> int { if (n == 0) { return 1; } '
    b'return odd(n - 1); }\n'
    b'fn odd(n: int) -> int { if (n == 0) { return 0; } '
    b'return even(n - 1); }\nputchar 64 + even(4);\n'
  )
  generated = subprocess.run(
    [str(stage3_path)], input=fixture, capture_output=True, check=False
  )
  assert generated.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  program = tmp_path / 'program'
  program.write_bytes(binary)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'A'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex37_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX37_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let p = "hello";\nputchar 64 + strlen(p);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'E'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex38_rebuilds_the_write_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex38_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX34_COMPILER_BINARY, source)
  assert hex_source == HEX38_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX38_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixture = (
    b'let p = alloc(2);\np[0] = 65;\np[1] = 66;\n' b'write(bytes(p), 2);\nputchar 67;\n'
  )
  generated = subprocess.run(
    [str(codegen)], input=fixture, capture_output=True, check=False
  )
  assert generated.returncode == 0
  generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  native_hex = _run_binary(HEX34_COMPILER_BINARY, fixture)
  native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
  for label, payload in (
    ('codegen', generated_binary),
    ('compiler', native_binary),
  ):
    path = tmp_path / f'write-{label}'
    path.write_bytes(payload)
    path.chmod(0o755)
    completed = subprocess.run([str(path)], capture_output=True, check=False)
    assert completed.stdout == b'ABC', label
    assert completed.returncode == 0, label


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex38_rebuilds_the_self_hosted_assembler(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex38_assembler.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX38_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX38_ASSEMBLER_HEX11.encode()
  assembler = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert assembler == HEX38_ASSEMBLER_BINARY
  path = tmp_path / 'assembler'
  path.write_bytes(assembler)
  path.chmod(0o755)
  hex_source = b'48 c7 c0 3c 00 00 00 31 ff 0f 05\n'
  completed = subprocess.run(
    [str(path)], input=hex_source, capture_output=True, check=False
  )
  assert completed.returncode == 0
  assert completed.stdout == bytes.fromhex('48c7c03c00000031ff0f05')


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex38_self_hosted_pipeline_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex38_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX38_CODEGEN_BINARY)
  codegen.chmod(0o755)
  assembler = tmp_path / 'assembler'
  assembler.write_bytes(HEX38_ASSEMBLER_BINARY)
  assembler.chmod(0o755)

  def build(text: bytes) -> bytes:
    generated = subprocess.run(
      [str(codegen)], input=text, capture_output=True, check=False
    )
    assert generated.returncode == 0
    assembled = subprocess.run(
      [str(assembler)], input=generated.stdout, capture_output=True, check=False
    )
    assert assembled.returncode == 0
    return assembled.stdout

  stage2 = build(source)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = subprocess.run(
    [str(assembler)], input=stage3_hex.stdout, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2
  stage3_path = tmp_path / 'stage3'
  stage3_path.write_bytes(stage3.stdout)
  stage3_path.chmod(0o755)
  fixture = b'let p = alloc(2);\np[0] = 65;\np[1] = 66;\nputs p;\n'
  generated = subprocess.run(
    [str(stage3_path)], input=fixture, capture_output=True, check=False
  )
  assert generated.returncode == 0
  program_bytes = subprocess.run(
    [str(assembler)], input=generated.stdout, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'AB'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex38_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX38_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let p = "hello";\nputchar 64 + strlen(p);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'E'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex39_rebuilds_the_stdlib_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex39_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX34_COMPILER_BINARY, source)
  assert hex_source == HEX39_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX39_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'let a = "abc";\nlet b = "abd";\n' b'if (strcmp(a, b) < 0) { putchar 65; }\n',
      b'A',
    ),
    (b'let d = alloc(8);\nstrcpy(d, "hi");\nputs d;\n', b'hi'),
    (b'print_int(123);\nputchar 10;\n', b'123\n'),
    (b'print_int(0 - 12);\nputchar 10;\n', b'-12\n'),
    (b'printf1("%d\\n", 42);\n', b'42\n'),
    (b'printf2("%s=%d\\n", "x", 7);\n', b'x=7\n'),
    (b'printf3("%c%c%c\\n", 65, 66, 67);\n', b'ABC\n'),
    (b'printf0("100%%\\n");\n', b'100%\n'),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX34_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'stdlib-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex39_rebuilds_the_self_hosted_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex39_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX39_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX39_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX39_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = b'let s = "abc";\n' b'printf2("%s=%d\\n", s, 3);\n'
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  expected_hex = subprocess.run(
    [str(codegen)], input=fixture, capture_output=True, check=False
  )
  assert expected_hex.returncode == 0
  expected = _run_binary(HEX11_ASSEMBLER_BINARY, expected_hex.stdout)
  assert program_bytes.stdout == expected
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'abc=3\n'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex39_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX39_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'printf1("%d\\n", 42);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'42\n'


def test_hex11_builds_the_hex40_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX40_COMPILER_HEX11.encode())
  assert compiler == HEX40_COMPILER_BINARY
  assert sha256(compiler) == HEX40_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex40_rebuilds_the_operator_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex40_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX40_COMPILER_BINARY, source)
  assert hex_source == HEX40_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX40_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'putchar 64 + !0;\n', b'A'),
    (b'putchar 64 + !5;\n', b'@'),
    (b'putchar 64 + (1 && 0);\n', b'@'),
    (b'putchar 64 + (0 || 3);\n', b'A'),
    (b'putchar 64 + -5 + 10;\n', b'E'),
    (
      b'let x = 0;\n'
      b'if (x != 0 && 10 / x > 1) { putchar 70; } else { putchar 84; }\n',
      b'T',
    ),
    (
      b'let x = 0;\n' b'if (x == 0 || 10 / x > 1) { putchar 84; }\n',
      b'T',
    ),
    (
      b'fn add(a: int, b: int) -> int { return a + b; }\n'
      b'let f = add;\nputchar 64 + f(1, 2);\n',
      b'C',
    ),
    (
      b'fn add(a: int, b: int) -> int { return a + b; }\n'
      b'fn apply(f: fnptr, x: int) -> int { return f(x, x); }\n'
      b'putchar 64 + apply(add, 3);\n',
      b'F',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX40_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'operator-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex40_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex40_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX40_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex40_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex40_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX40_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX40_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX40_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'fn add(a: int, b: int) -> int { return a + b; }\n'
    b'fn apply(f: fnptr, x: int) -> int { return f(x, x); }\n'
    b'let f = add;\n'
    b'putchar 64 + f(1, 2);\nputchar 64 + apply(add, 3);\n'
    b'if (!0 && -5 < 0) { putchar 67; }\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'CFC'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex40_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX40_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'putchar 64 + (1 && 1);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'A'


def test_hex11_builds_the_hex41_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX41_COMPILER_HEX11.encode())
  assert compiler == HEX41_COMPILER_BINARY
  assert sha256(compiler) == HEX41_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex41_rebuilds_the_include_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex41_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX41_COMPILER_BINARY, source)
  assert hex_source == HEX41_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX41_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  native = tmp_path / 'compiler'
  native.write_bytes(HEX41_COMPILER_BINARY)
  native.chmod(0o755)
  (tmp_path / 'hello.txt').write_text('abc\n', encoding='utf-8')
  (tmp_path / 'lib.sods').write_text(
    'fn double(n: int) -> int { return n * 2; }\n', encoding='utf-8'
  )
  (tmp_path / 'lib2.sods').write_text(
    'include "lib.sods"\n' 'fn triple(n: int) -> int { return double(n) + n; }\n',
    encoding='utf-8',
  )
  fixtures = (
    (
      b'struct P { a: int; b: int; c: int; d: int; e: int; }\n'
      b'let p = P { a: 1, b: 2, c: 3, d: 4, e: 5 };\n'
      b'putchar 64 + p.e;\n',
      b'E',
    ),
    (
      b'struct A { a: int; b: int; }\n'
      b'struct B { c: int; d: int; }\n'
      b'struct C { e: int; f: int; }\n'
      b'struct D { g: int; h: int; }\n'
      b'struct E { i: int; j: int; }\n'
      b'struct F { k: int; l: int; }\n'
      b'let f = F { k: 6, l: 7 };\nputchar 64 + f.l;\n',
      b'G',
    ),
    (
      b'let buf = alloc(64);\n'
      b'let n = slurp("hello.txt", bytes(buf), 64);\n'
      b'putchar 48 + n;\nputs buf;\n',
      b'4abc\n',
    ),
    (
      b'include "lib.sods"\nputchar 64 + double(3);\n',
      b'F',
    ),
    (
      b'include "lib2.sods"\nputchar 64 + triple(3);\n',
      b'I',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    for label, tool in (('codegen', codegen), ('compiler', native)):
      generated = subprocess.run(
        [str(tool)],
        input=fixture,
        cwd=str(tmp_path),
        capture_output=True,
        check=False,
      )
      assert generated.returncode == 0, f'{label} {index}'
      payload = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
      path = tmp_path / f'include-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run(
        [str(path)],
        cwd=str(tmp_path),
        capture_output=True,
        check=False,
      )
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex41_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex41_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX41_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex41_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex41_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX41_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX41_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX41_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  (tmp_path / 'lib.sods').write_text(
    'fn double(n: int) -> int { return n * 2; }\n', encoding='utf-8'
  )
  (tmp_path / 'lib2.sods').write_text(
    'include "lib.sods"\n' 'fn triple(n: int) -> int { return double(n) + n; }\n',
    encoding='utf-8',
  )
  fixture = (
    b'include "lib2.sods"\n'
    b'struct P { a: int; b: int; c: int; d: int; e: int; }\n'
    b'let p = P { a: 1, b: 2, c: 3, d: 4, e: 5 };\n'
    b'putchar 64 + triple(3);\nputchar 64 + p.e;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)],
    input=fixture,
    cwd=str(tmp_path),
    capture_output=True,
    check=False,
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run(
    [str(program)], cwd=str(tmp_path), capture_output=True, check=False
  )
  assert run.returncode == 0
  assert run.stdout == b'IE'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex41_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX41_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'struct P { a: int; b: int; c: int; d: int; e: int; }\n'
    b'let p = P { a: 1, b: 2, c: 3, d: 4, e: 5 };\nputchar 64 + p.e;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'E'


def test_hex11_builds_the_hex42_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX42_COMPILER_HEX11.encode())
  assert compiler == HEX42_COMPILER_BINARY
  assert sha256(compiler) == HEX42_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex42_rebuilds_the_typed_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex42_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX42_COMPILER_BINARY, source)
  assert hex_source == HEX42_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX42_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'let s = 0;\n'
      b'for (let i = 0; i < 5; i = i + 1) { s = s + i; }\n'
      b'putchar 64 + s;\n',
      b'J',
    ),
    (
      b'let s = 0;\n'
      b'for (let i = 0; i < 10; i = i + 1) {\n'
      b'  if (i == 3) { break; }\n  s = s + 1;\n}\n'
      b'putchar 64 + s;\n',
      b'C',
    ),
    (
      b'let x = 2;\n'
      b'switch (x) { case 1: putchar 65; break; case 2: putchar 66; break;'
      b' default: putchar 90; }\n',
      b'B',
    ),
    (
      b'let x = 1;\n' b'switch (x) { case 1: putchar 65; case 2: putchar 66; }\n',
      b'AB',
    ),
    (
      b'struct A { x: int; y: int; }\n'
      b'struct B { a: A; z: int; }\n'
      b'let b = B { a: A { x: 65, y: 66 }, z: 67 };\n'
      b'putchar b.a.x;\nputchar b.a.y;\nputchar b.z;\n',
      b'ABC',
    ),
    (
      b'struct A { x: int; y: int; }\n'
      b'struct B { a: A; z: int; }\n'
      b'fn get(b: B) -> int { return b.a.y; }\n'
      b'let b = B { a: A { x: 65, y: 66 }, z: 67 };\n'
      b'putchar get(b);\n',
      b'B',
    ),
    (
      b'struct A { x: int; y: int; }\n'
      b'fn make() -> A { return A { x: 65, y: 66 }; }\n'
      b'let a = make();\nputchar a.y;\n',
      b'B',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX42_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'typed-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex42_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex42_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX42_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex42_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex42_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX42_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX42_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX42_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'struct A { x: int; y: int; }\n'
    b'struct B { a: A; z: int; }\n'
    b'let b = B { a: A { x: 65, y: 66 }, z: 67 };\n'
    b'let s = 0;\n'
    b'for (let i = 0; i < 3; i = i + 1) { s = s + i; }\n'
    b'switch (s) { case 3: putchar b.a.x; break; default: putchar 90; }\n'
    b'putchar b.z;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'AC'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex42_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX42_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let x = 2;\n'
    b'switch (x) { case 1: putchar 65; break; case 2: putchar 66; break; }\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'B'


def test_hex11_builds_the_hex43_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX43_COMPILER_HEX11.encode())
  assert compiler == HEX43_COMPILER_BINARY
  assert sha256(compiler) == HEX43_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex43_rebuilds_the_do_union_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex43_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX43_COMPILER_BINARY, source)
  assert hex_source == HEX43_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX43_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'let i = 0;\n' b'do { putchar 65 + i; i = i + 1; } while (i < 3);\n',
      b'ABC',
    ),
    (
      b'let i = 0;\nlet s = 0;\n'
      b'do { i = i + 1; if (i == 2) { continue; } s = s + 1; } '
      b'while (i < 4);\nputchar 64 + s;\n',
      b'C',
    ),
    (
      b'let s = 0;\n'
      b'for (let i = 0; i < 10; i = i + 1) {\n'
      b'  if (i == 3) { continue; }\n  s = s + 1;\n}\n'
      b'putchar 64 + s;\n',
      b'I',
    ),
    (
      b'let i = 0;\nlet s = 0;\n'
      b'while (i < 5) { i = i + 1; if (i == 3) { continue; } '
      b's = s + 1; }\nputchar 64 + s;\n',
      b'D',
    ),
    (
      b'enum Color { RED, GREEN = 5, BLUE }\n' b'putchar 64 + BLUE;\n',
      b'F',
    ),
    (
      b'union U { a: int; b: ptr8; }\n' b'let u = U { a: 65 };\nputchar u.a;\n',
      b'A',
    ),
    (
      b'union U { a: int; b: ptr8; }\n'
      b'let u = U { a: 65 };\nu.a = 66;\nputchar u.a;\n',
      b'B',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX43_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'do-union-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex43_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex43_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX43_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex43_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex43_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX43_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX43_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX43_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'enum E { A, B = 3, C }\n'
    b'union U { a: int; b: ptr8; }\n'
    b'let u = U { a: 65 };\n'
    b'let i = 0;\n'
    b'do { putchar u.a + i; i = i + 1; } while (i < 2);\n'
    b'putchar 64 + C;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'ABD'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex43_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX43_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'enum E { A, B = 2, C }\nputchar 64 + C;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'C'


def test_hex11_builds_the_hex44_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX44_COMPILER_HEX11.encode())
  assert compiler == HEX44_COMPILER_BINARY
  assert sha256(compiler) == HEX44_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex44_rebuilds_the_bitwise_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex44_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX44_COMPILER_BINARY, source)
  assert hex_source == HEX44_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX44_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'putchar 64 + (6 & 3);\n', b'B'),
    (b'putchar 64 + (6 | 3);\n', b'G'),
    (b'putchar 64 + (6 ^ 3);\n', b'E'),
    (b'putchar 64 + (~0 & 7);\n', b'G'),
    (b'putchar 64 + (1 << 4);\n', b'P'),
    (b'putchar 64 + (32 >> 3);\n', b'D'),
    (b'putchar 64 + (1 + 2 << 2);\n', b'L'),
    (b'putchar 64 + (6 & 3 | 8);\n', b'J'),
    (
      b'typedef int Count;\nstruct P { n: Count; }\n'
      b'let p = P { n: 65 };\nputchar p.n;\n',
      b'A',
    ),
    (
      b'typedef int Count;\n'
      b'fn add(a: Count, b: Count) -> Count { return a + b; }\n'
      b'putchar 64 + add(1, 2);\n',
      b'C',
    ),
    (
      b'struct P { n: int; }\ntypedef P Point;\n'
      b'let p = Point { n: 65 };\nputchar p.n;\n',
      b'A',
    ),
    (
      b'union U { a: int; b: int; }\ntypedef U Both;\n'
      b'let u = Both { a: 65 };\nputchar u.a;\n',
      b'A',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX44_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'bitwise-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex44_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex44_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX44_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex44_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex44_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX44_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX44_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX44_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'typedef int Byte;\n'
    b'struct P { b: Byte; }\n'
    b'typedef P Point;\n'
    b'let p = Point { b: 65 };\n'
    b'putchar p.b | 1;\n'
    b'putchar 64 + ((1 << 2) ^ 1);\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'AE'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex44_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX44_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'putchar 64 + (6 ^ 3);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'E'


def test_hex11_builds_the_hex45_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX45_COMPILER_HEX11.encode())
  assert compiler == HEX45_COMPILER_BINARY
  assert sha256(compiler) == HEX45_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex45_rebuilds_the_goto_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex45_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX45_COMPILER_BINARY, source)
  assert hex_source == HEX45_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX45_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'let i = 0;\n'
      b'loop: putchar 65 + i; i = i + 1;\n'
      b'if (i < 3) { goto loop; }\n',
      b'ABC',
    ),
    (b'goto skip;\nputchar 88;\nskip: putchar 65;\n', b'A'),
    (
      b'let i = 0;\n'
      b'again: i = i + 1;\n'
      b'if (i < 4) { goto again; }\nputchar 64 + i;\n',
      b'D',
    ),
    (b'struct P { a: int; b: int; }\nputchar 64 + sizeof(P);\n', b'P'),
    (b'putchar 64 + sizeof(int);\n', b'H'),
    (
      b'typedef int Count;\nstruct P { a: Count; b: Count; }\n'
      b'putchar 64 + sizeof(P);\n',
      b'P',
    ),
    (b'union U { a: int; b: ptr8; }\nputchar 64 + sizeof(U);\n', b'H'),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX45_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'goto-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex45_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex45_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX45_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex45_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex45_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX45_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX45_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX45_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'struct P { a: int; b: int; }\n'
    b'putchar 64 + sizeof(P);\n'
    b'let i = 0;\n'
    b'again: i = i + 1;\n'
    b'if (i < 3) { goto again; }\n'
    b'putchar 64 + i;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'PC'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex45_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX45_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'putchar 64 + sizeof(int);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'H'


def test_hex11_builds_the_hex46_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX46_COMPILER_HEX11.encode())
  assert compiler == HEX46_COMPILER_BINARY
  assert sha256(compiler) == HEX46_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex46_rebuilds_the_pointer_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex46_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX46_COMPILER_BINARY, source)
  assert hex_source == HEX46_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX46_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'struct P { a: int; b: int; }\n'
      b'fn get(p: ptr(P)) -> int { return p->b; }\n'
      b'let x = P { a: 65, b: 66 };\nputchar get(&x);\n',
      b'B',
    ),
    (
      b'struct P { a: int; b: int; }\n'
      b'let x = P { a: 65, b: 66 };\nlet q = &x;\nputchar q->a;\n',
      b'A',
    ),
    (
      b'struct P { a: int; b: int; }\n'
      b'let arr = [P { a: 65, b: 66 }, P { a: 67, b: 68 }];\n'
      b'putchar arr[0].a;\nputchar arr[1].b;\n',
      b'AD',
    ),
    (
      b'struct P { a: int; b: int; }\n'
      b'fn get(p: ptr(P)) -> int { return p[0].a; }\n'
      b'let arr = [P { a: 65, b: 66 }];\nputchar get(arr);\n',
      b'A',
    ),
    (
      b'struct P { a: int; b: int; }\n'
      b'fn get(p: ptr(P)) -> int { return p->a; }\n'
      b'let arr = [P { a: 65, b: 66 }];\nputchar get(arr);\n',
      b'A',
    ),
    (b'struct P { a: int; b: int; }\nputchar 64 + sizeof(ptr(P));\n', b'H'),
    (
      b'struct P { a: int; b: int; }\n'
      b'let arr = [P { a: 65, b: 66 }, P { a: 67, b: 68 }];\n'
      b'putchar arr[1].a;\n',
      b'C',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX46_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'pointer-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex46_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex46_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX46_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex46_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex46_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX46_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX46_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX46_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'struct P { a: int; b: int; }\n'
    b'fn get(p: ptr(P)) -> int { return p->b; }\n'
    b'let arr = [P { a: 65, b: 66 }, P { a: 67, b: 68 }];\n'
    b'putchar get(arr);\nputchar arr[0].a;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'BA'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex46_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX46_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'struct P { a: int; b: int; }\n'
    b'let arr = [P { a: 65, b: 66 }, P { a: 67, b: 68 }];\n'
    b'putchar arr[1].b;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'D'


def test_hex11_builds_the_hex47_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX47_COMPILER_HEX11.encode())
  assert compiler == HEX47_COMPILER_BINARY
  assert sha256(compiler) == HEX47_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex47_rebuilds_the_sized_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex47_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX47_COMPILER_BINARY, source)
  assert hex_source == HEX47_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX47_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'struct P { a: char; b: short; c: int; d: long; }\n'
      b'putchar 64 + sizeof(P);\n',
      b'P',
    ),
    (
      b'putchar 64 + sizeof(char); putchar 64 + sizeof(short);\n'
      b'putchar 64 + sizeof(int); putchar 64 + sizeof(long);\n',
      b'ABDH',
    ),
    (
      b'struct P { a: char; b: char; }\n'
      b'let p = P { a: 65, b: 66 };\nputchar p.a; putchar p.b;\n',
      b'AB',
    ),
    (
      b'struct P { a: short; b: short; }\n'
      b'let p = P { a: 65, b: 66 };\nputchar p.a; putchar p.b;\n',
      b'AB',
    ),
    (
      b'struct P { a: int; b: int; }\n'
      b'let p = P { a: 65, b: 66 };\nputchar p.a; putchar p.b;\n',
      b'AB',
    ),
    (b'putchar (char)321;\n', b'A'),
    (
      b'struct P { a: char; b: short; c: int; d: long; }\n'
      b'let p = P { a: 65, b: 66, c: 67, d: 68 };\n'
      b'putchar p.a; putchar p.b; putchar p.c; putchar p.d;\n',
      b'ABCD',
    ),
    (
      b'struct P { a: char; b: short; c: int; d: long; }\n'
      b'let p = P { a: 65, b: 66, c: 67, d: 68 };\n'
      b'p.b = 90; putchar p.b;\n',
      b'Z',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX47_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'sized-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex47_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex47_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX47_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex47_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex47_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX47_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX47_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX47_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'struct P { a: char; b: short; c: int; d: long; }\n'
    b'putchar 64 + sizeof(P);\n'
    b'let p = P { a: 65, b: 66, c: 67, d: 68 };\n'
    b'putchar p.a; putchar p.b; putchar p.c; putchar p.d;\n'
    b'putchar (char)321;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'PABCDA'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex47_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX47_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'putchar 64 + sizeof(int);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'D'


def test_hex11_builds_the_hex48_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX48_COMPILER_HEX11.encode())
  assert compiler == HEX48_COMPILER_BINARY
  assert sha256(compiler) == HEX48_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex48_rebuilds_the_typed_global_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex48_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX48_COMPILER_BINARY, source)
  assert hex_source == HEX48_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX48_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'global a: char = 65; global b: short = 66;\n'
      b'global c: int = 67; global d: long = 68;\n'
      b'putchar a; putchar b; putchar c; putchar d;\n',
      b'ABCD',
    ),
    (b'global g: int = 65; g = 66; putchar g;\n', b'B'),
    (b'static global s: short = 65; putchar s;\n', b'A'),
    (b'global e: int = 65; extern global e: int; putchar e;\n', b'A'),
    (b'extern global late: int; global late = 65; putchar late;\n', b'A'),
    (b'static fn f() -> int { return 65; } putchar f();\n', b'A'),
    (
      b'extern fn f() -> int; fn f() -> int { return 65; } putchar f();\n',
      b'A',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX48_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'global-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex48_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex48_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX48_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex48_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex48_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX48_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX48_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX48_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'global a: char = 65;\nglobal b: short = 66;\n'
    b'global c: int = 67;\nglobal d: long = 68;\n'
    b'putchar a; putchar b; putchar c; putchar d;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'ABCD'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex48_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX48_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'global a: char = 65; putchar a;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'A'


def test_hex11_builds_the_hex49_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX49_COMPILER_HEX11.encode())
  assert compiler == HEX49_COMPILER_BINARY
  assert sha256(compiler) == HEX49_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex49_rebuilds_the_array_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex49_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX49_COMPILER_BINARY, source)
  assert hex_source == HEX49_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX49_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'global a: int[3];\na[0]=65; a[1]=66; a[2]=10;\n'
      b'putchar a[0]; putchar a[1];\n',
      b'AB',
    ),
    (
      b'global a: char[2];\na[0]=65; a[1]=66;\n' b'putchar a[0]; putchar a[1];\n',
      b'AB',
    ),
    (
      b'global a: short[2];\na[0]=65; a[1]=66;\n' b'putchar a[0]; putchar a[1];\n',
      b'AB',
    ),
    (
      b'global a: long[2];\na[0]=65; a[1]=66;\nputchar a[1];\n',
      b'B',
    ),
    (
      b'let a: int[2];\na[0]=65; a[1]=66;\nputchar a[1];\n',
      b'B',
    ),
    (
      b'let a: char[2];\na[0]=65; a[1]=66;\n' b'putchar a[0]; putchar a[1];\n',
      b'AB',
    ),
    (
      b'let a: long[2];\na[0]=65; a[1]=66;\nputchar a[1];\n',
      b'B',
    ),
    (b'const global N: int = 3; putchar 64 + N;\n', b'C'),
    (b'const global A: char = 65; putchar A;\n', b'A'),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX49_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'array-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex49_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex49_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX49_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex49_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex49_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX49_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX49_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX49_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'const global N: int = 3;\n'
    b'global a: int[3];\n'
    b'a[0]=65; a[1]=66;\n'
    b'putchar a[0]; putchar a[1];\n'
    b'putchar 64 + N;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'ABC'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex49_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX49_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'const global N: int = 3; putchar 64 + N;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'C'


def test_hex11_builds_the_hex50_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX50_COMPILER_HEX11.encode())
  assert compiler == HEX50_COMPILER_BINARY
  assert sha256(compiler) == HEX50_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex50_rebuilds_the_initializer_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex50_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX50_COMPILER_BINARY, source)
  assert hex_source == HEX50_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX50_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'global a: int[3] = [65, 66, 10];\n' b'putchar a[0]; putchar a[1];\n',
      b'AB',
    ),
    (
      b'global a: char[2] = [65, 66];\n' b'putchar a[0]; putchar a[1];\n',
      b'AB',
    ),
    (
      b'let a: int[3] = [65, 66, 67];\nputchar a[2];\n',
      b'C',
    ),
    (
      b'global a: int[2][2] = [[65,66],[67,68]];\n'
      b'putchar a[0][0]; putchar a[1][1];\n',
      b'AD',
    ),
    (
      b'global a: int[2][2];\na[0][1]=65; a[1][0]=66;\n'
      b'putchar a[0][1]; putchar a[1][0];\n',
      b'AB',
    ),
    (
      b'let a: int[2][2] = [[65,66],[67,68]];\nputchar a[1][0];\n',
      b'C',
    ),
    (
      b'global a: char[2][2] = [[65,66],[67,68]];\nputchar a[1][1];\n',
      b'D',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX50_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'arrayinit-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex50_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex50_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX50_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex50_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex50_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX50_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX50_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX50_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'global a: int[2][2] = [[65,66],[67,68]];\n'
    b'putchar a[0][0];\nputchar a[1][1];\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'AD'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex50_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX50_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'global a: int[2][2] = [[65,66],[67,68]];\nputchar a[1][0];\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'C'


def test_hex11_builds_the_hex51_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX51_COMPILER_HEX11.encode())
  assert compiler == HEX51_COMPILER_BINARY
  assert sha256(compiler) == HEX51_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex51_rebuilds_the_pointer_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex51_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX51_COMPILER_BINARY, source)
  assert hex_source == HEX51_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX51_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (b'let x = 5; let p = &x; putchar 64 + *p;\n', b'E'),
    (
      b'fn inc(p: ptr(int)) -> int { *p = *p + 1; return *p; }\n'
      b'let x = 5;\nputchar 64 + inc(&x);\nputchar 64 + x;\n',
      b'FF',
    ),
    (
      b'fn sum(p: ptr(int), n: int) -> int {\n'
      b'  let s = 0; let i = 0;\n'
      b'  while (i < n) { s = s + p[i]; i = i + 1; }\n'
      b'  return s;\n}\n'
      b'let a: int[3] = [1,2,3];\nputchar 64 + sum(a, 3);\n',
      b'F',
    ),
    (
      b'let x = 65; let p = &x; p[0] = 66; putchar *p;\n',
      b'B',
    ),
    (
      b'fn set(p: ptr(int)) -> int { p[0] = 65; return p[0]; }\n'
      b'let a: int[2] = [0,0];\nputchar set(a);\n',
      b'A',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX51_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'scalarptr-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex51_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex51_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX51_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex51_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex51_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX51_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX51_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX51_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'fn inc(p: ptr(int)) -> int { *p = *p + 1; return *p; }\n'
    b'let x = 65;\nputchar inc(&x);\nputchar x;\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'BB'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex51_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX51_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'let x = 5; let p = &x; putchar 64 + *p;\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'E'


def test_hex11_builds_the_hex52_compiler() -> None:
  compiler = _run_binary(HEX11_ASSEMBLER_BINARY, HEX52_COMPILER_HEX11.encode())
  assert compiler == HEX52_COMPILER_BINARY
  assert sha256(compiler) == HEX52_COMPILER_SHA256


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex52_rebuilds_the_variadic_codegen(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex52_codegen.sods').read_bytes()
  hex_source = _run_binary(HEX52_COMPILER_BINARY, source)
  assert hex_source == HEX52_CODEGEN_HEX11.encode()
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, hex_source)
  assert binary == HEX52_CODEGEN_BINARY
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(binary)
  codegen.chmod(0o755)
  fixtures = (
    (
      b'fn sum(n: int, ...) -> int { let s = 0; let i = 0;\n'
      b'  while (i < n) { s = s + va_arg(i); i = i + 1; }\n'
      b'  return s; }\nputchar 64 + sum(3, 1, 2, 3);\n',
      b'F',
    ),
    (
      b'fn first(...) -> int { return va_arg(0); }\n' b'putchar 65 + first(5);\n',
      b'F',
    ),
    (
      b'fn count(...) -> int { return va_count(); }\n'
      b'putchar 64 + count(1, 2, 3);\n',
      b'C',
    ),
    (
      b'fn pick(a: int, ...) -> int { return a + va_arg(0); }\n'
      b'putchar 64 + pick(1, 2);\n',
      b'C',
    ),
  )
  for index, (fixture, expected) in enumerate(fixtures):
    generated = subprocess.run(
      [str(codegen)], input=fixture, capture_output=True, check=False
    )
    assert generated.returncode == 0, f'codegen {index}'
    generated_binary = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
    native_hex = _run_binary(HEX52_COMPILER_BINARY, fixture)
    native_binary = _run_binary(HEX11_ASSEMBLER_BINARY, native_hex)
    for label, payload in (
      ('codegen', generated_binary),
      ('compiler', native_binary),
    ):
      path = tmp_path / f'variadic-{index}-{label}'
      path.write_bytes(payload)
      path.chmod(0o755)
      completed = subprocess.run([str(path)], capture_output=True, check=False)
      assert completed.stdout == expected, f'{label} {index}'
      assert completed.returncode == 0, f'{label} {index}'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex52_codegen_reaches_a_fixed_point(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex52_codegen.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX52_CODEGEN_BINARY)
  codegen.chmod(0o755)
  stage2_hex = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert stage2_hex.returncode == 0
  stage2 = _run_binary(HEX11_ASSEMBLER_BINARY, stage2_hex.stdout)
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2)
  stage2_path.chmod(0o755)
  stage3_hex = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3_hex.returncode == 0
  stage3 = _run_binary(HEX11_ASSEMBLER_BINARY, stage3_hex.stdout)
  assert stage3 == stage2


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex52_rebuilds_the_driver(tmp_path: Path) -> None:
  root = Path(__file__).resolve().parents[2]
  source = (root / 'tools' / 'hex52_driver.sods').read_bytes()
  codegen = tmp_path / 'codegen'
  codegen.write_bytes(HEX52_CODEGEN_BINARY)
  codegen.chmod(0o755)
  generated = subprocess.run(
    [str(codegen)], input=source, capture_output=True, check=False
  )
  assert generated.returncode == 0
  assert generated.stdout == HEX52_DRIVER_HEX11.encode()
  driver_bytes = _run_binary(HEX11_ASSEMBLER_BINARY, generated.stdout)
  assert driver_bytes == HEX52_DRIVER_BINARY
  driver = tmp_path / 'driver'
  driver.write_bytes(driver_bytes)
  driver.chmod(0o755)
  fixture = (
    b'fn count(...) -> int { return va_count(); }\n'
    b'fn first(...) -> int { return va_arg(0); }\n'
    b'putchar 64 + count(1,2,3);\nputchar 65 + first(3);\n'
  )
  program_bytes = subprocess.run(
    [str(driver)], input=fixture, capture_output=True, check=False
  )
  assert program_bytes.returncode == 0
  program = tmp_path / 'program'
  program.write_bytes(program_bytes.stdout)
  program.chmod(0o755)
  run = subprocess.run([str(program)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'CD'
  stage2 = subprocess.run([str(driver)], input=source, capture_output=True, check=False)
  assert stage2.returncode == 0
  stage2_path = tmp_path / 'stage2'
  stage2_path.write_bytes(stage2.stdout)
  stage2_path.chmod(0o755)
  stage3 = subprocess.run(
    [str(stage2_path)], input=source, capture_output=True, check=False
  )
  assert stage3.returncode == 0
  assert stage3.stdout == stage2.stdout


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_hex52_codegen_seed_runs(tmp_path: Path) -> None:
  path = tmp_path / 'codegen'
  path.write_bytes(HEX52_CODEGEN_BINARY)
  path.chmod(0o755)
  completed = subprocess.run(
    [str(path)],
    input=b'fn first(...) -> int { return va_arg(0); }\nputchar 65 + first(5);\n',
    capture_output=True,
    check=False,
  )
  assert completed.returncode == 0
  binary = _run_binary(HEX11_ASSEMBLER_BINARY, completed.stdout)
  stage = tmp_path / 'generated'
  stage.write_bytes(binary)
  stage.chmod(0o755)
  run = subprocess.run([str(stage)], capture_output=True, check=False)
  assert run.returncode == 0
  assert run.stdout == b'F'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_stage1_runs_and_prints(tmp_path: Path) -> None:
  path = tmp_path / 'stage1'
  path.write_bytes(stage1_binary())
  path.chmod(0o755)
  completed = subprocess.run([str(path)], capture_output=True, check=False)
  assert completed.returncode == 0
  assert completed.stdout == b'stage1\n'


@pytest.mark.skipif(not X86_64_LINUX, reason='needs Linux x86-64')
def test_stage0_runs_directly(tmp_path: Path) -> None:
  path = tmp_path / 'stage0'
  path.write_bytes(stage0_binary())
  path.chmod(0o755)
  completed = subprocess.run([str(path)], check=False)
  assert completed.returncode == 42


def test_seed_round_trip_and_tampering(tmp_path: Path) -> None:
  directory = tmp_path / 'seed'
  written = write_seed(directory, SEED)
  assert (directory / 'seed.json').exists()
  assert (directory / 'exit42.hex0').exists()
  assert (directory / 'hex0-exit42').exists()
  assert (directory / 'stage1.hex1').exists()
  assert (directory / 'hex1-stage1').exists()
  assert (directory / 'hex1-assembler.hex0').exists()
  assert (directory / 'hex1-assembler').exists()
  assert (directory / 'hex2-assembler.hex1').exists()
  assert (directory / 'hex2-assembler').exists()
  assert (directory / 'stage2.hex2').exists()
  assert (directory / 'hex2-stage2').exists()
  assert (directory / 'hex3-assembler.hex2').exists()
  assert (directory / 'hex3-assembler').exists()
  assert (directory / 'stage3.hex3').exists()
  assert (directory / 'hex3-stage3').exists()
  assert (directory / 'hex4-assembler.hex3').exists()
  assert (directory / 'hex4-assembler').exists()
  assert (directory / 'stage4.hex4').exists()
  assert (directory / 'hex4-stage4').exists()
  assert (directory / 'hex5-assembler.hex4').exists()
  assert (directory / 'hex5-assembler').exists()
  assert (directory / 'stage5.hex5').exists()
  assert (directory / 'hex5-stage5').exists()
  assert (directory / 'hex6-assembler.hex5').exists()
  assert (directory / 'hex6-assembler').exists()
  assert (directory / 'stage6.hex6').exists()
  assert (directory / 'hex6-stage6').exists()
  assert (directory / 'hex7-assembler.hex6').exists()
  assert (directory / 'hex7-assembler').exists()
  assert (directory / 'stage7.hex7').exists()
  assert (directory / 'hex7-stage7').exists()
  assert (directory / 'hex8-assembler.hex7').exists()
  assert (directory / 'hex8-assembler').exists()
  assert (directory / 'stage8.hex8').exists()
  assert (directory / 'hex8-stage8').exists()
  assert (directory / 'hex9-assembler.hex8').exists()
  assert (directory / 'hex9-assembler').exists()
  assert (directory / 'stage9.hex9').exists()
  assert (directory / 'hex9-stage9').exists()
  assert (directory / 'hex10-assembler.hex9').exists()
  assert (directory / 'hex10-assembler').exists()
  assert (directory / 'stage10.hex10').exists()
  assert (directory / 'hex10-stage10').exists()
  assert (directory / 'hex11-assembler.hex10').exists()
  assert (directory / 'hex11-assembler').exists()
  assert (directory / 'hex11-linker.hex10').exists()
  assert (directory / 'hex11-linker').exists()
  assert (directory / 'stage11.hex11').exists()
  assert (directory / 'hex11-stage11').exists()
  assert (directory / 'hex12-compiler.hex11').exists()
  assert (directory / 'hex12-compiler').exists()
  assert (directory / 'stage12.hex11').exists()
  assert (directory / 'hex12-stage12').exists()
  assert (directory / 'hex13-compiler.hex11').exists()
  assert (directory / 'hex13-compiler').exists()
  assert (directory / 'stage13.hex11').exists()
  assert (directory / 'hex13-stage13').exists()
  assert (directory / 'hex14-compiler.hex11').exists()
  assert (directory / 'hex14-compiler').exists()
  assert (directory / 'stage14.hex11').exists()
  assert (directory / 'hex14-stage14').exists()
  assert (directory / 'hex15-compiler.hex11').exists()
  assert (directory / 'hex15-compiler').exists()
  assert (directory / 'stage15.hex11').exists()
  assert (directory / 'hex15-stage15').exists()
  assert (directory / 'hex16-compiler.hex11').exists()
  assert (directory / 'hex16-compiler').exists()
  assert (directory / 'stage16.hex11').exists()
  assert (directory / 'hex16-stage16').exists()
  assert (directory / 'hex17-compiler.hex11').exists()
  assert (directory / 'hex17-compiler').exists()
  assert (directory / 'stage17.hex11').exists()
  assert (directory / 'hex17-stage17').exists()
  assert (directory / 'hex18-compiler.hex11').exists()
  assert (directory / 'hex18-compiler').exists()
  assert (directory / 'stage18.hex11').exists()
  assert (directory / 'hex18-stage18').exists()
  assert (directory / 'hex19-compiler.hex11').exists()
  assert (directory / 'hex19-compiler').exists()
  assert (directory / 'stage19.hex11').exists()
  assert (directory / 'hex19-stage19').exists()
  assert (directory / 'hex20-compiler.hex11').exists()
  assert (directory / 'hex20-compiler').exists()
  assert (directory / 'stage20.hex11').exists()
  assert (directory / 'hex20-stage20').exists()
  assert (directory / 'hex21-compiler.hex11').exists()
  assert (directory / 'hex21-compiler').exists()
  assert (directory / 'stage21.hex11').exists()
  assert (directory / 'hex21-stage21').exists()
  assert (directory / 'hex22-compiler.hex11').exists()
  assert (directory / 'hex22-compiler').exists()
  assert (directory / 'stage22.hex11').exists()
  assert (directory / 'hex22-stage22').exists()
  assert (directory / 'hex23-compiler.hex11').exists()
  assert (directory / 'hex23-compiler').exists()
  assert (directory / 'stage23.hex11').exists()
  assert (directory / 'hex23-stage23').exists()
  assert (directory / 'hex24-compiler.hex11').exists()
  assert (directory / 'hex24-compiler').exists()
  assert (directory / 'stage24.hex11').exists()
  assert (directory / 'hex24-stage24').exists()
  assert (directory / 'hex25-compiler.hex11').exists()
  assert (directory / 'hex25-compiler').exists()
  assert (directory / 'stage25.hex11').exists()
  assert (directory / 'hex25-stage25').exists()
  assert (directory / 'hex26-compiler.hex11').exists()
  assert (directory / 'hex26-compiler').exists()
  assert (directory / 'stage26.hex11').exists()
  assert (directory / 'hex26-stage26').exists()
  assert (directory / 'hex27-compiler.hex11').exists()
  assert (directory / 'hex27-compiler').exists()
  assert (directory / 'hex27-tokenizer.hex11').exists()
  assert (directory / 'hex27-tokenizer').exists()
  assert (directory / 'hex28-compiler.hex11').exists()
  assert (directory / 'hex28-compiler').exists()
  assert (directory / 'hex28-parser.hex11').exists()
  assert (directory / 'hex28-parser').exists()
  assert (directory / 'hex29-compiler.hex11').exists()
  assert (directory / 'hex29-compiler').exists()
  assert (directory / 'hex29-codegen.hex11').exists()
  assert (directory / 'hex29-codegen').exists()
  assert (directory / 'hex30-compiler.hex11').exists()
  assert (directory / 'hex30-compiler').exists()
  assert (directory / 'hex30-codegen.hex11').exists()
  assert (directory / 'hex30-codegen').exists()
  assert (directory / 'hex31-codegen.hex11').exists()
  assert (directory / 'hex31-codegen').exists()
  assert (directory / 'hex32-codegen.hex11').exists()
  assert (directory / 'hex32-codegen').exists()
  assert (directory / 'hex33-codegen.hex11').exists()
  assert (directory / 'hex33-codegen').exists()
  assert (directory / 'hex34-compiler.hex11').exists()
  assert (directory / 'hex34-compiler').exists()
  assert (directory / 'hex34-codegen.hex11').exists()
  assert (directory / 'hex34-codegen').exists()
  assert (directory / 'hex35-codegen.hex11').exists()
  assert (directory / 'hex35-codegen').exists()
  assert (directory / 'hex36-codegen.hex11').exists()
  assert (directory / 'hex36-codegen').exists()
  assert (directory / 'hex37-codegen.hex11').exists()
  assert (directory / 'hex37-codegen').exists()
  assert (directory / 'hex38-codegen.hex11').exists()
  assert (directory / 'hex38-codegen').exists()
  assert (directory / 'hex38-assembler.hex11').exists()
  assert (directory / 'hex38-assembler').exists()
  assert (directory / 'hex39-codegen.hex11').exists()
  assert (directory / 'hex39-codegen').exists()
  assert (directory / 'hex39-driver.hex11').exists()
  assert (directory / 'hex39-driver').exists()
  assert (directory / 'hex40-compiler.hex11').exists()
  assert (directory / 'hex40-compiler').exists()
  assert (directory / 'hex40-codegen.hex11').exists()
  assert (directory / 'hex40-codegen').exists()
  assert (directory / 'hex40-driver.hex11').exists()
  assert (directory / 'hex40-driver').exists()
  assert (directory / 'hex41-compiler.hex11').exists()
  assert (directory / 'hex41-compiler').exists()
  assert (directory / 'hex41-codegen.hex11').exists()
  assert (directory / 'hex41-codegen').exists()
  assert (directory / 'hex41-driver.hex11').exists()
  assert (directory / 'hex41-driver').exists()
  assert (directory / 'hex42-compiler.hex11').exists()
  assert (directory / 'hex42-compiler').exists()
  assert (directory / 'hex42-codegen.hex11').exists()
  assert (directory / 'hex42-codegen').exists()
  assert (directory / 'hex42-driver.hex11').exists()
  assert (directory / 'hex42-driver').exists()
  assert (directory / 'hex43-compiler.hex11').exists()
  assert (directory / 'hex43-compiler').exists()
  assert (directory / 'hex43-codegen.hex11').exists()
  assert (directory / 'hex43-codegen').exists()
  assert (directory / 'hex43-driver.hex11').exists()
  assert (directory / 'hex43-driver').exists()
  assert (directory / 'hex44-compiler.hex11').exists()
  assert (directory / 'hex44-compiler').exists()
  assert (directory / 'hex44-codegen.hex11').exists()
  assert (directory / 'hex44-codegen').exists()
  assert (directory / 'hex44-driver.hex11').exists()
  assert (directory / 'hex44-driver').exists()
  assert (directory / 'hex45-compiler.hex11').exists()
  assert (directory / 'hex45-compiler').exists()
  assert (directory / 'hex45-codegen.hex11').exists()
  assert (directory / 'hex45-codegen').exists()
  assert (directory / 'hex45-driver.hex11').exists()
  assert (directory / 'hex45-driver').exists()
  assert (directory / 'hex46-compiler.hex11').exists()
  assert (directory / 'hex46-compiler').exists()
  assert (directory / 'hex46-codegen.hex11').exists()
  assert (directory / 'hex46-codegen').exists()
  assert (directory / 'hex46-driver.hex11').exists()
  assert (directory / 'hex46-driver').exists()
  assert (directory / 'hex47-compiler.hex11').exists()
  assert (directory / 'hex47-compiler').exists()
  assert (directory / 'hex47-codegen.hex11').exists()
  assert (directory / 'hex47-codegen').exists()
  assert (directory / 'hex47-driver.hex11').exists()
  assert (directory / 'hex47-driver').exists()
  assert (directory / 'hex48-compiler.hex11').exists()
  assert (directory / 'hex48-compiler').exists()
  assert (directory / 'hex48-codegen.hex11').exists()
  assert (directory / 'hex48-codegen').exists()
  assert (directory / 'hex48-driver.hex11').exists()
  assert (directory / 'hex48-driver').exists()
  assert (directory / 'hex49-compiler.hex11').exists()
  assert (directory / 'hex49-compiler').exists()
  assert (directory / 'hex49-codegen.hex11').exists()
  assert (directory / 'hex49-codegen').exists()
  assert (directory / 'hex49-driver.hex11').exists()
  assert (directory / 'hex49-driver').exists()
  assert (directory / 'hex50-compiler.hex11').exists()
  assert (directory / 'hex50-compiler').exists()
  assert (directory / 'hex50-codegen.hex11').exists()
  assert (directory / 'hex50-codegen').exists()
  assert (directory / 'hex50-driver.hex11').exists()
  assert (directory / 'hex50-driver').exists()
  assert (directory / 'hex51-compiler.hex11').exists()
  assert (directory / 'hex51-compiler').exists()
  assert (directory / 'hex51-codegen.hex11').exists()
  assert (directory / 'hex51-codegen').exists()
  assert (directory / 'hex51-driver.hex11').exists()
  assert (directory / 'hex51-driver').exists()
  assert (directory / 'hex52-compiler.hex11').exists()
  assert (directory / 'hex52-compiler').exists()
  assert (directory / 'hex52-codegen.hex11').exists()
  assert (directory / 'hex52-codegen').exists()
  assert (directory / 'hex52-driver.hex11').exists()
  assert (directory / 'hex52-driver').exists()
  assert len(written) == 227
  artifacts = verify_seed(directory)
  assert [artifact.name for artifact in artifacts] == [
    'hex0-exit42',
    'hex1-stage1',
    'hex1-assembler',
    'hex2-assembler',
    'hex2-stage2',
    'hex3-assembler',
    'hex3-stage3',
    'hex4-assembler',
    'hex4-stage4',
    'hex5-assembler',
    'hex5-stage5',
    'hex6-assembler',
    'hex6-stage6',
    'hex7-assembler',
    'hex7-stage7',
    'hex8-assembler',
    'hex8-stage8',
    'hex9-assembler',
    'hex9-stage9',
    'hex10-assembler',
    'hex10-stage10',
    'hex11-assembler',
    'hex11-linker',
    'hex11-stage11',
    'hex12-compiler',
    'hex12-stage12',
    'hex13-compiler',
    'hex13-stage13',
    'hex14-compiler',
    'hex14-stage14',
    'hex15-compiler',
    'hex15-stage15',
    'hex16-compiler',
    'hex16-stage16',
    'hex17-compiler',
    'hex17-stage17',
    'hex18-compiler',
    'hex18-stage18',
    'hex19-compiler',
    'hex19-stage19',
    'hex20-compiler',
    'hex20-stage20',
    'hex21-compiler',
    'hex21-stage21',
    'hex22-compiler',
    'hex22-stage22',
    'hex23-compiler',
    'hex23-stage23',
    'hex24-compiler',
    'hex24-stage24',
    'hex25-compiler',
    'hex25-stage25',
    'hex26-compiler',
    'hex26-stage26',
    'hex27-compiler',
    'hex27-tokenizer',
    'hex28-compiler',
    'hex28-parser',
    'hex29-compiler',
    'hex29-codegen',
    'hex30-compiler',
    'hex30-codegen',
    'hex31-codegen',
    'hex32-codegen',
    'hex33-codegen',
    'hex34-compiler',
    'hex34-codegen',
    'hex35-codegen',
    'hex36-codegen',
    'hex37-codegen',
    'hex38-codegen',
    'hex38-assembler',
    'hex39-codegen',
    'hex39-driver',
    'hex40-compiler',
    'hex40-codegen',
    'hex40-driver',
    'hex41-compiler',
    'hex41-codegen',
    'hex41-driver',
    'hex42-compiler',
    'hex42-codegen',
    'hex42-driver',
    'hex43-compiler',
    'hex43-codegen',
    'hex43-driver',
    'hex44-compiler',
    'hex44-codegen',
    'hex44-driver',
    'hex45-compiler',
    'hex45-codegen',
    'hex45-driver',
    'hex46-compiler',
    'hex46-codegen',
    'hex46-driver',
    'hex47-compiler',
    'hex47-codegen',
    'hex47-driver',
    'hex48-compiler',
    'hex48-codegen',
    'hex48-driver',
    'hex49-compiler',
    'hex49-codegen',
    'hex49-driver',
    'hex50-compiler',
    'hex50-codegen',
    'hex50-driver',
    'hex51-compiler',
    'hex51-codegen',
    'hex51-driver',
    'hex52-compiler',
    'hex52-codegen',
    'hex52-driver',
  ]

  binary = directory / 'hex0-exit42'
  data = bytearray(binary.read_bytes())
  data[-1] ^= 1
  binary.write_bytes(bytes(data))
  with pytest.raises(BootstrapError, match='binary hash'):
    verify_seed(directory)

  source = directory / 'exit42.hex0'
  source.write_text('00\n', encoding='utf-8')
  with pytest.raises(BootstrapError, match='assembled source hash'):
    verify_seed(directory)


def test_stage1_seed_tampering(tmp_path: Path) -> None:
  directory = tmp_path / 'seed'
  write_seed(directory, SEED)
  source = directory / 'stage1.hex1'
  source.write_text('90\n', encoding='utf-8')
  with pytest.raises(BootstrapError, match='assembled source hash'):
    verify_seed(directory)


def test_bootstrap_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['bootstrap', 'list']) == 0
  listing = capsys.readouterr().out
  assert 'hex0-exit42' in listing
  assert 'hex1-stage1' in listing
  assert 'hex1-assembler' in listing
  assert 'hex2-assembler' in listing
  assert 'hex2-stage2' in listing
  assert 'hex3-assembler' in listing
  assert 'hex3-stage3' in listing
  assert 'hex4-assembler' in listing
  assert 'hex4-stage4' in listing
  assert 'hex5-assembler' in listing
  assert 'hex5-stage5' in listing
  assert 'hex6-assembler' in listing
  assert 'hex6-stage6' in listing
  assert 'hex7-assembler' in listing
  assert 'hex7-stage7' in listing
  assert 'hex8-assembler' in listing
  assert 'hex8-stage8' in listing
  assert 'hex9-assembler' in listing
  assert 'hex9-stage9' in listing
  assert 'hex10-assembler' in listing
  assert 'hex10-stage10' in listing
  assert 'hex11-assembler' in listing
  assert 'hex11-linker' in listing
  assert 'hex11-stage11' in listing
  assert 'hex12-compiler' in listing
  assert 'hex12-stage12' in listing
  assert 'hex13-compiler' in listing
  assert 'hex13-stage13' in listing
  assert 'hex14-compiler' in listing
  assert 'hex14-stage14' in listing
  assert 'hex15-compiler' in listing
  assert 'hex15-stage15' in listing
  assert 'hex16-compiler' in listing
  assert 'hex16-stage16' in listing
  assert 'hex17-compiler' in listing
  assert 'hex17-stage17' in listing
  assert 'hex18-compiler' in listing
  assert 'hex18-stage18' in listing
  assert 'hex19-compiler' in listing
  assert 'hex19-stage19' in listing
  assert 'hex20-compiler' in listing
  assert 'hex20-stage20' in listing
  assert 'hex21-compiler' in listing
  assert 'hex21-stage21' in listing
  assert 'hex22-compiler' in listing
  assert 'hex22-stage22' in listing
  assert 'hex23-compiler' in listing
  assert 'hex23-stage23' in listing
  assert 'hex24-compiler' in listing
  assert 'hex24-stage24' in listing
  assert 'hex25-compiler' in listing
  assert 'hex25-stage25' in listing
  assert 'hex26-compiler' in listing
  assert 'hex26-stage26' in listing
  assert 'hex27-compiler' in listing
  assert 'hex27-tokenizer' in listing
  assert 'hex28-compiler' in listing
  assert 'hex28-parser' in listing
  assert 'hex29-compiler' in listing
  assert 'hex29-codegen' in listing
  assert 'hex30-compiler' in listing
  assert 'hex30-codegen' in listing
  assert 'hex31-codegen' in listing
  assert 'hex32-codegen' in listing
  assert 'hex33-codegen' in listing
  assert 'hex34-compiler' in listing
  assert 'hex34-codegen' in listing
  assert 'hex35-codegen' in listing
  assert 'hex36-codegen' in listing
  assert 'hex37-codegen' in listing
  assert 'hex38-codegen' in listing
  assert 'hex38-assembler' in listing
  assert 'hex39-codegen' in listing
  assert 'hex39-driver' in listing
  assert 'hex40-compiler' in listing
  assert 'hex40-codegen' in listing
  assert 'hex40-driver' in listing
  assert 'hex41-compiler' in listing
  assert 'hex41-codegen' in listing
  assert 'hex41-driver' in listing
  assert 'hex42-compiler' in listing
  assert 'hex42-codegen' in listing
  assert 'hex42-driver' in listing
  assert 'hex43-compiler' in listing
  assert 'hex43-codegen' in listing
  assert 'hex43-driver' in listing
  assert 'hex44-compiler' in listing
  assert 'hex44-codegen' in listing
  assert 'hex44-driver' in listing
  assert 'hex45-compiler' in listing
  assert 'hex45-codegen' in listing
  assert 'hex45-driver' in listing
  assert 'hex46-compiler' in listing
  assert 'hex46-codegen' in listing
  assert 'hex46-driver' in listing
  assert 'hex47-compiler' in listing
  assert 'hex47-codegen' in listing
  assert 'hex47-driver' in listing
  assert 'hex48-compiler' in listing
  assert 'hex48-codegen' in listing
  assert 'hex48-driver' in listing
  assert 'hex49-compiler' in listing
  assert 'hex49-codegen' in listing
  assert 'hex49-driver' in listing
  assert 'hex50-compiler' in listing
  assert 'hex50-codegen' in listing
  assert 'hex50-driver' in listing
  assert 'hex51-compiler' in listing
  assert 'hex51-codegen' in listing
  assert 'hex51-driver' in listing
  assert 'hex52-compiler' in listing
  assert 'hex52-codegen' in listing
  assert 'hex52-driver' in listing

  seed_dir = tmp_path / 'seed'
  assert main(['bootstrap', 'seed', '--output', str(seed_dir)]) == 0
  assert (seed_dir / 'seed.json').exists()
  assert main(['bootstrap', 'verify', '--seed', str(seed_dir)]) == 0
  assert 'verified 113 artifact(s)' in capsys.readouterr().out

  output = tmp_path / 'stage0'
  assert main(['bootstrap', 'stage0', '--output', str(output)]) == 0
  assert output.exists()
  assert output.stat().st_mode & 0o111
  stage1 = tmp_path / 'stage1'
  assert main(['bootstrap', 'stage1', '--output', str(stage1)]) == 0
  assert stage1.exists()
  assert stage1.stat().st_mode & 0o111
  assembler = tmp_path / 'hex1-assembler'
  assert main(['bootstrap', 'assembler', '--output', str(assembler)]) == 0
  assert assembler.exists()
  source = tmp_path / 'stage1.hex1'
  source.write_text(STAGE1_SOURCE, encoding='utf-8')
  assembled = tmp_path / 'compiled-stage1'
  assert (
    main(
      [
        'bootstrap',
        'hex1',
        '--source',
        str(source),
        '--output',
        str(assembled),
      ]
    )
    == 0
  )
  assert assembled.read_bytes() == STAGE1_BINARY

  hex2_assembler = tmp_path / 'hex2-assembler'
  assert main(['bootstrap', 'hex2-assembler', '--output', str(hex2_assembler)]) == 0
  assert hex2_assembler.read_bytes() == HEX2_ASSEMBLER_BINARY
  stage2_source = tmp_path / 'stage2.hex2'
  stage2_source.write_text(STAGE2_SOURCE, encoding='utf-8')
  stage2 = tmp_path / 'stage2'
  assert (
    main(
      [
        'bootstrap',
        'hex2',
        '--source',
        str(stage2_source),
        '--output',
        str(stage2),
      ]
    )
    == 0
  )
  assert stage2.read_bytes() == STAGE2_BINARY

  hex3_assembler = tmp_path / 'hex3-assembler'
  assert main(['bootstrap', 'hex3-assembler', '--output', str(hex3_assembler)]) == 0
  assert hex3_assembler.read_bytes() == HEX3_ASSEMBLER_BINARY
  stage3_source = tmp_path / 'stage3.hex3'
  stage3_source.write_text(STAGE3_SOURCE, encoding='utf-8')
  stage3 = tmp_path / 'stage3'
  assert (
    main(
      [
        'bootstrap',
        'hex3',
        '--source',
        str(stage3_source),
        '--output',
        str(stage3),
      ]
    )
    == 0
  )
  assert stage3.read_bytes() == STAGE3_BINARY

  hex4_assembler = tmp_path / 'hex4-assembler'
  assert main(['bootstrap', 'hex4-assembler', '--output', str(hex4_assembler)]) == 0
  assert hex4_assembler.read_bytes() == HEX4_ASSEMBLER_BINARY
  stage4_source = tmp_path / 'stage4.hex4'
  stage4_source.write_text(STAGE4_SOURCE, encoding='utf-8')
  stage4 = tmp_path / 'stage4'
  assert (
    main(
      [
        'bootstrap',
        'hex4',
        '--source',
        str(stage4_source),
        '--output',
        str(stage4),
      ]
    )
    == 0
  )
  assert stage4.read_bytes() == STAGE4_BINARY

  hex5_assembler = tmp_path / 'hex5-assembler'
  assert main(['bootstrap', 'hex5-assembler', '--output', str(hex5_assembler)]) == 0
  assert hex5_assembler.read_bytes() == HEX5_ASSEMBLER_BINARY
  stage5_source = tmp_path / 'stage5.hex5'
  stage5_source.write_text(STAGE5_SOURCE, encoding='utf-8')
  stage5 = tmp_path / 'stage5'
  assert (
    main(
      [
        'bootstrap',
        'hex5',
        '--source',
        str(stage5_source),
        '--output',
        str(stage5),
      ]
    )
    == 0
  )
  assert stage5.read_bytes() == STAGE5_BINARY

  hex6_assembler = tmp_path / 'hex6-assembler'
  assert main(['bootstrap', 'hex6-assembler', '--output', str(hex6_assembler)]) == 0
  assert hex6_assembler.read_bytes() == HEX6_ASSEMBLER_BINARY
  stage6_source = tmp_path / 'stage6.hex6'
  stage6_source.write_text(STAGE6_SOURCE, encoding='utf-8')
  stage6 = tmp_path / 'stage6'
  assert (
    main(
      [
        'bootstrap',
        'hex6',
        '--source',
        str(stage6_source),
        '--output',
        str(stage6),
      ]
    )
    == 0
  )
  assert stage6.read_bytes() == STAGE6_BINARY

  hex7_assembler = tmp_path / 'hex7-assembler'
  assert main(['bootstrap', 'hex7-assembler', '--output', str(hex7_assembler)]) == 0
  assert hex7_assembler.read_bytes() == HEX7_ASSEMBLER_BINARY
  stage7_source = tmp_path / 'stage7.hex7'
  stage7_source.write_text(STAGE7_SOURCE, encoding='utf-8')
  stage7 = tmp_path / 'stage7'
  assert (
    main(
      [
        'bootstrap',
        'hex7',
        '--source',
        str(stage7_source),
        '--output',
        str(stage7),
      ]
    )
    == 0
  )
  assert stage7.read_bytes() == STAGE7_BINARY

  hex8_assembler = tmp_path / 'hex8-assembler'
  assert main(['bootstrap', 'hex8-assembler', '--output', str(hex8_assembler)]) == 0
  assert hex8_assembler.read_bytes() == HEX8_ASSEMBLER_BINARY
  stage8_source = tmp_path / 'stage8.hex8'
  stage8_source.write_text(STAGE8_SOURCE, encoding='utf-8')
  stage8 = tmp_path / 'stage8'
  assert (
    main(
      [
        'bootstrap',
        'hex8',
        '--source',
        str(stage8_source),
        '--output',
        str(stage8),
      ]
    )
    == 0
  )
  assert stage8.read_bytes() == STAGE8_BINARY

  hex9_assembler = tmp_path / 'hex9-assembler'
  assert main(['bootstrap', 'hex9-assembler', '--output', str(hex9_assembler)]) == 0
  assert hex9_assembler.read_bytes() == HEX9_ASSEMBLER_BINARY
  stage9_source = tmp_path / 'stage9.hex9'
  stage9_source.write_text(STAGE9_SOURCE, encoding='utf-8')
  stage9 = tmp_path / 'stage9'
  assert (
    main(
      [
        'bootstrap',
        'hex9',
        '--source',
        str(stage9_source),
        '--output',
        str(stage9),
      ]
    )
    == 0
  )
  assert stage9.read_bytes() == STAGE9_BINARY

  hex10_assembler = tmp_path / 'hex10-assembler'
  assert main(['bootstrap', 'hex10-assembler', '--output', str(hex10_assembler)]) == 0
  assert hex10_assembler.read_bytes() == HEX10_ASSEMBLER_BINARY
  stage10_source = tmp_path / 'stage10.hex10'
  stage10_source.write_text(STAGE10_SOURCE, encoding='utf-8')
  stage10 = tmp_path / 'stage10'
  assert (
    main(
      [
        'bootstrap',
        'hex10',
        '--source',
        str(stage10_source),
        '--output',
        str(stage10),
      ]
    )
    == 0
  )
  assert stage10.read_bytes() == STAGE10_BINARY

  hex11_assembler = tmp_path / 'hex11-assembler'
  assert main(['bootstrap', 'hex11-assembler', '--output', str(hex11_assembler)]) == 0
  assert hex11_assembler.read_bytes() == HEX11_ASSEMBLER_BINARY
  linker = tmp_path / 'hex11-linker'
  assert main(['bootstrap', 'linker', '--output', str(linker)]) == 0
  assert linker.read_bytes() == HEX11_LINKER_BINARY
  stage11_source = tmp_path / 'stage11.hex11'
  stage11_source.write_text(STAGE11_SOURCE, encoding='utf-8')
  stage11 = tmp_path / 'stage11'
  assert (
    main(
      [
        'bootstrap',
        'hex11',
        '--source',
        str(stage11_source),
        '--output',
        str(stage11),
      ]
    )
    == 0
  )
  assert stage11.read_bytes() == STAGE11_BINARY

  hex12_compiler = tmp_path / 'hex12-compiler'
  assert main(['bootstrap', 'hex12-compiler', '--output', str(hex12_compiler)]) == 0
  assert hex12_compiler.read_bytes() == HEX12_COMPILER_BINARY
  program = tmp_path / 'program.sods'
  program.write_text(STAGE12_PROGRAM_SOURCE, encoding='utf-8')
  hex_source = tmp_path / 'program.hex11'
  assert (
    main(['bootstrap', 'hex12', '--source', str(program), '--output', str(hex_source)])
    == 0
  )
  assert hex_source.read_text(encoding='utf-8') == STAGE12_SOURCE
  compiled = tmp_path / 'compiled'
  assert (
    main(['bootstrap', 'compile', '--source', str(program), '--output', str(compiled)])
    == 0
  )
  assert compiled.read_bytes()[:4] == b'\x7fELF'
  if X86_64_LINUX:
    run = subprocess.run([str(compiled)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == b'hex12\n'
  stage12 = tmp_path / 'stage12'
  assert (
    main(
      [
        'bootstrap',
        'stage12',
        '--output',
        str(stage12),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage12 output hex12' in capsys.readouterr().out

  hex13_compiler = tmp_path / 'hex13-compiler'
  assert main(['bootstrap', 'hex13-compiler', '--output', str(hex13_compiler)]) == 0
  assert hex13_compiler.read_bytes() == HEX13_COMPILER_BINARY
  stage13_program = tmp_path / 'stage13.sods'
  stage13_program.write_text(STAGE13_PROGRAM_SOURCE, encoding='utf-8')
  stage13_source = tmp_path / 'stage13.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex13',
        '--source',
        str(stage13_program),
        '--output',
        str(stage13_source),
      ]
    )
    == 0
  )
  assert stage13_source.read_text(encoding='utf-8') == STAGE13_SOURCE
  stage13 = tmp_path / 'stage13'
  assert (
    main(
      [
        'bootstrap',
        'stage13',
        '--output',
        str(stage13),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage13 output hex13' in capsys.readouterr().out

  hex14_compiler = tmp_path / 'hex14-compiler'
  assert main(['bootstrap', 'hex14-compiler', '--output', str(hex14_compiler)]) == 0
  assert hex14_compiler.read_bytes() == HEX14_COMPILER_BINARY
  stage14_program = tmp_path / 'stage14.sods'
  stage14_program.write_text(STAGE14_PROGRAM_SOURCE, encoding='utf-8')
  stage14_source = tmp_path / 'stage14.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex14',
        '--source',
        str(stage14_program),
        '--output',
        str(stage14_source),
      ]
    )
    == 0
  )
  assert stage14_source.read_text(encoding='utf-8') == STAGE14_SOURCE
  stage14 = tmp_path / 'stage14'
  assert (
    main(
      [
        'bootstrap',
        'stage14',
        '--output',
        str(stage14),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage14 output hex14' in capsys.readouterr().out

  hex15_compiler = tmp_path / 'hex15-compiler'
  assert main(['bootstrap', 'hex15-compiler', '--output', str(hex15_compiler)]) == 0
  assert hex15_compiler.read_bytes() == HEX15_COMPILER_BINARY
  stage15_program = tmp_path / 'stage15.sods'
  stage15_program.write_text(STAGE15_PROGRAM_SOURCE, encoding='utf-8')
  stage15_source = tmp_path / 'stage15.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex15',
        '--source',
        str(stage15_program),
        '--output',
        str(stage15_source),
      ]
    )
    == 0
  )
  assert stage15_source.read_text(encoding='utf-8') == STAGE15_SOURCE
  stage15 = tmp_path / 'stage15'
  assert (
    main(
      [
        'bootstrap',
        'stage15',
        '--output',
        str(stage15),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage15 output hex15' in capsys.readouterr().out

  hex16_compiler = tmp_path / 'hex16-compiler'
  assert main(['bootstrap', 'hex16-compiler', '--output', str(hex16_compiler)]) == 0
  assert hex16_compiler.read_bytes() == HEX16_COMPILER_BINARY
  stage16_program = tmp_path / 'stage16.sods'
  stage16_program.write_text(STAGE16_PROGRAM_SOURCE, encoding='utf-8')
  stage16_source = tmp_path / 'stage16.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex16',
        '--source',
        str(stage16_program),
        '--output',
        str(stage16_source),
      ]
    )
    == 0
  )
  assert stage16_source.read_text(encoding='utf-8') == STAGE16_SOURCE
  stage16 = tmp_path / 'stage16'
  assert (
    main(
      [
        'bootstrap',
        'stage16',
        '--output',
        str(stage16),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage16 output hex16' in capsys.readouterr().out

  hex17_compiler = tmp_path / 'hex17-compiler'
  assert main(['bootstrap', 'hex17-compiler', '--output', str(hex17_compiler)]) == 0
  assert hex17_compiler.read_bytes() == HEX17_COMPILER_BINARY
  stage17_program = tmp_path / 'stage17.sods'
  stage17_program.write_text(STAGE17_PROGRAM_SOURCE, encoding='utf-8')
  stage17_source = tmp_path / 'stage17.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex17',
        '--source',
        str(stage17_program),
        '--output',
        str(stage17_source),
      ]
    )
    == 0
  )
  assert stage17_source.read_text(encoding='utf-8') == STAGE17_SOURCE
  stage17 = tmp_path / 'stage17'
  assert (
    main(
      [
        'bootstrap',
        'stage17',
        '--output',
        str(stage17),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage17 output hex17' in capsys.readouterr().out

  hex18_compiler = tmp_path / 'hex18-compiler'
  assert main(['bootstrap', 'hex18-compiler', '--output', str(hex18_compiler)]) == 0
  assert hex18_compiler.read_bytes() == HEX18_COMPILER_BINARY
  stage18_program = tmp_path / 'stage18.sods'
  stage18_program.write_text(STAGE18_PROGRAM_SOURCE, encoding='utf-8')
  stage18_source = tmp_path / 'stage18.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex18',
        '--source',
        str(stage18_program),
        '--output',
        str(stage18_source),
      ]
    )
    == 0
  )
  assert stage18_source.read_text(encoding='utf-8') == STAGE18_SOURCE
  stage18 = tmp_path / 'stage18'
  assert (
    main(
      [
        'bootstrap',
        'stage18',
        '--output',
        str(stage18),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage18 output hex18' in capsys.readouterr().out

  hex19_compiler = tmp_path / 'hex19-compiler'
  assert main(['bootstrap', 'hex19-compiler', '--output', str(hex19_compiler)]) == 0
  assert hex19_compiler.read_bytes() == HEX19_COMPILER_BINARY
  stage19_program = tmp_path / 'stage19.sods'
  stage19_program.write_text(STAGE19_PROGRAM_SOURCE, encoding='utf-8')
  stage19_source = tmp_path / 'stage19.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex19',
        '--source',
        str(stage19_program),
        '--output',
        str(stage19_source),
      ]
    )
    == 0
  )
  assert stage19_source.read_text(encoding='utf-8') == STAGE19_SOURCE
  stage19 = tmp_path / 'stage19'
  assert (
    main(
      [
        'bootstrap',
        'stage19',
        '--output',
        str(stage19),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage19 output hex19' in capsys.readouterr().out

  hex20_compiler = tmp_path / 'hex20-compiler'
  assert main(['bootstrap', 'hex20-compiler', '--output', str(hex20_compiler)]) == 0
  assert hex20_compiler.read_bytes() == HEX20_COMPILER_BINARY
  stage20_program = tmp_path / 'stage20.sods'
  stage20_program.write_text(STAGE20_PROGRAM_SOURCE, encoding='utf-8')
  stage20_source = tmp_path / 'stage20.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex20',
        '--source',
        str(stage20_program),
        '--output',
        str(stage20_source),
      ]
    )
    == 0
  )
  assert stage20_source.read_text(encoding='utf-8') == STAGE20_SOURCE
  stage20 = tmp_path / 'stage20'
  assert (
    main(
      [
        'bootstrap',
        'stage20',
        '--output',
        str(stage20),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage20 output hex20' in capsys.readouterr().out

  hex21_compiler = tmp_path / 'hex21-compiler'
  assert main(['bootstrap', 'hex21-compiler', '--output', str(hex21_compiler)]) == 0
  assert hex21_compiler.read_bytes() == HEX21_COMPILER_BINARY
  stage21_program = tmp_path / 'stage21.sods'
  stage21_program.write_text(STAGE21_PROGRAM_SOURCE, encoding='utf-8')
  stage21_source = tmp_path / 'stage21.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex21',
        '--source',
        str(stage21_program),
        '--output',
        str(stage21_source),
      ]
    )
    == 0
  )
  assert stage21_source.read_text(encoding='utf-8') == STAGE21_SOURCE
  stage21 = tmp_path / 'stage21'
  assert (
    main(
      [
        'bootstrap',
        'stage21',
        '--output',
        str(stage21),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage21 output hex21' in capsys.readouterr().out

  hex22_compiler = tmp_path / 'hex22-compiler'
  assert main(['bootstrap', 'hex22-compiler', '--output', str(hex22_compiler)]) == 0
  assert hex22_compiler.read_bytes() == HEX22_COMPILER_BINARY
  stage22_program = tmp_path / 'stage22.sods'
  stage22_program.write_text(STAGE22_PROGRAM_SOURCE, encoding='utf-8')
  stage22_source = tmp_path / 'stage22.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex22',
        '--source',
        str(stage22_program),
        '--output',
        str(stage22_source),
      ]
    )
    == 0
  )
  assert stage22_source.read_text(encoding='utf-8') == STAGE22_SOURCE
  stage22 = tmp_path / 'stage22'
  assert (
    main(
      [
        'bootstrap',
        'stage22',
        '--output',
        str(stage22),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage22 output hex22' in capsys.readouterr().out

  hex23_compiler = tmp_path / 'hex23-compiler'
  assert main(['bootstrap', 'hex23-compiler', '--output', str(hex23_compiler)]) == 0
  assert hex23_compiler.read_bytes() == HEX23_COMPILER_BINARY
  stage23_program = tmp_path / 'stage23.sods'
  stage23_program.write_text(STAGE23_PROGRAM_SOURCE, encoding='utf-8')
  stage23_source = tmp_path / 'stage23.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex23',
        '--source',
        str(stage23_program),
        '--output',
        str(stage23_source),
      ]
    )
    == 0
  )
  assert stage23_source.read_text(encoding='utf-8') == STAGE23_SOURCE
  stage23 = tmp_path / 'stage23'
  assert (
    main(
      [
        'bootstrap',
        'stage23',
        '--output',
        str(stage23),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage23 output hex23' in capsys.readouterr().out

  hex24_compiler = tmp_path / 'hex24-compiler'
  assert main(['bootstrap', 'hex24-compiler', '--output', str(hex24_compiler)]) == 0
  assert hex24_compiler.read_bytes() == HEX24_COMPILER_BINARY
  stage24_program = tmp_path / 'stage24.sods'
  stage24_program.write_text(STAGE24_PROGRAM_SOURCE, encoding='utf-8')
  stage24_source = tmp_path / 'stage24.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex24',
        '--source',
        str(stage24_program),
        '--output',
        str(stage24_source),
      ]
    )
    == 0
  )
  assert stage24_source.read_text(encoding='utf-8') == STAGE24_SOURCE
  stage24 = tmp_path / 'stage24'
  assert (
    main(
      [
        'bootstrap',
        'stage24',
        '--output',
        str(stage24),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage24 output hex24' in capsys.readouterr().out

  hex25_compiler = tmp_path / 'hex25-compiler'
  assert main(['bootstrap', 'hex25-compiler', '--output', str(hex25_compiler)]) == 0
  assert hex25_compiler.read_bytes() == HEX25_COMPILER_BINARY
  stage25_program = tmp_path / 'stage25.sods'
  stage25_program.write_text(STAGE25_PROGRAM_SOURCE, encoding='utf-8')
  stage25_source = tmp_path / 'stage25.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex25',
        '--source',
        str(stage25_program),
        '--output',
        str(stage25_source),
      ]
    )
    == 0
  )
  assert stage25_source.read_text(encoding='utf-8') == STAGE25_SOURCE
  stage25 = tmp_path / 'stage25'
  assert (
    main(
      [
        'bootstrap',
        'stage25',
        '--output',
        str(stage25),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage25 output hex25' in capsys.readouterr().out

  hex26_compiler = tmp_path / 'hex26-compiler'
  assert main(['bootstrap', 'hex26-compiler', '--output', str(hex26_compiler)]) == 0
  assert hex26_compiler.read_bytes() == HEX26_COMPILER_BINARY
  stage26_program = tmp_path / 'stage26.sods'
  stage26_program.write_text(STAGE26_PROGRAM_SOURCE, encoding='utf-8')
  stage26_source = tmp_path / 'stage26.hex11'
  assert (
    main(
      [
        'bootstrap',
        'hex26',
        '--source',
        str(stage26_program),
        '--output',
        str(stage26_source),
      ]
    )
    == 0
  )
  assert stage26_source.read_text(encoding='utf-8') == STAGE26_SOURCE
  stage26 = tmp_path / 'stage26'
  assert (
    main(
      [
        'bootstrap',
        'stage26',
        '--output',
        str(stage26),
        '--run',
      ]
    )
    == 0
  )
  assert 'stage26 output hex26' in capsys.readouterr().out

  hex27_compiler = tmp_path / 'hex27-compiler'
  assert main(['bootstrap', 'hex27-compiler', '--output', str(hex27_compiler)]) == 0
  assert hex27_compiler.read_bytes() == HEX27_COMPILER_BINARY
  tokenizer = tmp_path / 'hex27-tokenizer'
  assert main(['bootstrap', 'tokenizer', '--output', str(tokenizer)]) == 0
  assert tokenizer.read_bytes() == HEX27_TOKENIZER_BINARY
  hex28_compiler = tmp_path / 'hex28-compiler'
  assert main(['bootstrap', 'hex28-compiler', '--output', str(hex28_compiler)]) == 0
  assert hex28_compiler.read_bytes() == HEX28_COMPILER_BINARY
  parser = tmp_path / 'hex28-parser'
  assert main(['bootstrap', 'parser', '--output', str(parser)]) == 0
  assert parser.read_bytes() == HEX28_PARSER_BINARY
  hex29_compiler = tmp_path / 'hex29-compiler'
  assert main(['bootstrap', 'hex29-compiler', '--output', str(hex29_compiler)]) == 0
  assert hex29_compiler.read_bytes() == HEX29_COMPILER_BINARY
  codegen = tmp_path / 'hex30-codegen'
  assert main(['bootstrap', 'codegen', '--output', str(codegen)]) == 0
  assert codegen.read_bytes() == HEX52_CODEGEN_BINARY
  hex30_compiler = tmp_path / 'hex30-compiler'
  assert main(['bootstrap', 'hex30-compiler', '--output', str(hex30_compiler)]) == 0
  assert hex30_compiler.read_bytes() == HEX30_COMPILER_BINARY
  if X86_64_LINUX:
    assert main(['bootstrap', 'stage0', '--output', str(output), '--run']) == 0
    assert 'stage0 exit 42' in capsys.readouterr().out
    assert main(['bootstrap', 'stage1', '--output', str(stage1), '--run']) == 0
    assert 'stage1 output stage1' in capsys.readouterr().out
    assert main(['bootstrap', 'stage2', '--output', str(stage2), '--run']) == 0
    assert 'stage2 output hex2' in capsys.readouterr().out
    assert main(['bootstrap', 'stage3', '--output', str(stage3), '--run']) == 0
    assert 'stage3 output hex3' in capsys.readouterr().out
    assert main(['bootstrap', 'stage4', '--output', str(stage4), '--run']) == 0
    assert 'stage4 output hex4' in capsys.readouterr().out
    assert main(['bootstrap', 'stage5', '--output', str(stage5), '--run']) == 0
    assert 'stage5 output hex5' in capsys.readouterr().out
    assert main(['bootstrap', 'stage6', '--output', str(stage6), '--run']) == 0
    assert 'stage6 output hex6' in capsys.readouterr().out
    assert main(['bootstrap', 'stage7', '--output', str(stage7), '--run']) == 0
    assert 'stage7 output hex7' in capsys.readouterr().out
    assert main(['bootstrap', 'stage8', '--output', str(stage8), '--run']) == 0
    assert 'stage8 output hex8' in capsys.readouterr().out
    assert main(['bootstrap', 'stage9', '--output', str(stage9), '--run']) == 0
    assert 'stage9 output hex9' in capsys.readouterr().out
    assert main(['bootstrap', 'stage10', '--output', str(stage10), '--run']) == 0
    assert 'stage10 output hex10' in capsys.readouterr().out
    assert main(['bootstrap', 'stage11', '--output', str(stage11), '--run']) == 0
    assert 'stage11 output hex11' in capsys.readouterr().out
