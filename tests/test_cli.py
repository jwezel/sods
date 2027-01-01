from __future__ import annotations

from pathlib import Path

from sods import __version__
from sods.cli.main import main
from sods.core.hashing import sha256


def test_version(capsys) -> None:
  assert main(['version']) == 0
  assert f'sods {__version__}' in capsys.readouterr().out


def test_hash_prints_guix_base32(tmp_path: Path, capsys) -> None:
  path = tmp_path / 'empty'
  path.write_bytes(b'')
  assert main(['hash', '--bare', str(path)]) == 0
  assert capsys.readouterr().out.strip() == sha256(b'').base32()


def test_hash_prints_hex_and_names(tmp_path: Path, capsys) -> None:
  path = tmp_path / 'empty'
  path.write_bytes(b'')
  assert main(['hash', '--format', 'hex', str(path)]) == 0
  assert capsys.readouterr().out.strip() == f"{sha256(b'').hexdigest}  {path}"


def test_hash_reports_missing_files(capsys) -> None:
  assert main(['hash', '/does/not/exist']) == 1
  assert 'No such file' in capsys.readouterr().err


def test_no_command_prints_help(capsys) -> None:
  assert main([]) == 0
  assert 'SOftware Distribution System' in capsys.readouterr().out
