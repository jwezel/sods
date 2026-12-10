from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

import pytest

from sods.bootstrap import (
  EXIT42_HEX0,
  EXIT42_SHA256,
  HEX1_ASSEMBLER_BINARY,
  HEX1_ASSEMBLER_SHA256,
  SEED,
  STAGE1_BINARY,
  STAGE1_SHA256,
  STAGE1_SOURCE,
  BootstrapError,
  assemble_hex0,
  assemble_hex1,
  stage0_binary,
  stage1_binary,
  verify_seed,
  write_seed,
)
from sods.cli.main import main
from sods.core.hashing import sha256

X86_64_LINUX = sys.platform == 'linux' and platform.machine().lower() in {
  'x86_64',
  'amd64',
}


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
  assert len(written) == 7
  artifacts = verify_seed(directory)
  assert [artifact.name for artifact in artifacts] == [
    'hex0-exit42',
    'hex1-stage1',
    'hex1-assembler',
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

  seed_dir = tmp_path / 'seed'
  assert main(['bootstrap', 'seed', '--output', str(seed_dir)]) == 0
  assert (seed_dir / 'seed.json').exists()
  assert main(['bootstrap', 'verify', '--seed', str(seed_dir)]) == 0
  assert 'verified 3 artifact(s)' in capsys.readouterr().out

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
  if X86_64_LINUX:
    assert main(['bootstrap', 'stage0', '--output', str(output), '--run']) == 0
    assert 'stage0 exit 42' in capsys.readouterr().out
    assert main(['bootstrap', 'stage1', '--output', str(stage1), '--run']) == 0
    assert 'stage1 output stage1' in capsys.readouterr().out
