from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

import pytest

from sods.bootstrap import (
  EXIT42_HEX0,
  EXIT42_SHA256,
  SEED,
  BootstrapError,
  assemble_hex0,
  stage0_binary,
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
  assert len(written) == 3
  artifacts = verify_seed(directory)
  assert [artifact.name for artifact in artifacts] == ['hex0-exit42']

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


def test_bootstrap_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['bootstrap', 'list']) == 0
  assert 'hex0-exit42' in capsys.readouterr().out

  seed_dir = tmp_path / 'seed'
  assert main(['bootstrap', 'seed', '--output', str(seed_dir)]) == 0
  assert (seed_dir / 'seed.json').exists()
  assert main(['bootstrap', 'verify', '--seed', str(seed_dir)]) == 0
  assert 'verified 1 artifact(s)' in capsys.readouterr().out

  output = tmp_path / 'stage0'
  assert main(['bootstrap', 'stage0', '--output', str(output)]) == 0
  assert output.exists()
  assert output.stat().st_mode & 0o111
  if X86_64_LINUX:
    assert main(['bootstrap', 'stage0', '--output', str(output), '--run']) == 0
    assert 'stage0 exit 42' in capsys.readouterr().out
