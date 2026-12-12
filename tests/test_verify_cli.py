'''Tests for ``sods verify``.'''

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.pkgs.buildsystems import trivial_build_system
from sods.pkgs.package import Package


def _args(tmp_path: Path, *extra: str) -> list[str]:
  return [
    'verify',
    'verify-demo',
    '--store-dir',
    str(tmp_path / 'store'),
    '--db',
    str(tmp_path / 'db.sqlite'),
    *extra,
  ]


def test_verify_rejects_an_unknown_package(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  assert (
    main(
      [
        'verify',
        'missing-package',
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
      ]
    )
    == 1
  )
  assert 'unknown package' in capsys.readouterr().err


def test_verify_rebuilds_a_package(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  demo = Package(
    'verify-demo',
    '1.0',
    build_system=trivial_build_system,
    impure_host_toolchain=True,
  )
  monkeypatch.setattr('sods.cli.verify.package_by_name', lambda name: demo)
  assert main(_args(tmp_path)) == 0
  output = capsys.readouterr().out
  assert 'reproducible yes' in output


def test_verify_json(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  demo = Package(
    'verify-demo',
    '1.0',
    build_system=trivial_build_system,
    impure_host_toolchain=True,
  )
  monkeypatch.setattr('sods.cli.verify.package_by_name', lambda name: demo)
  assert main(_args(tmp_path, '--json')) == 0
  payload = json.loads(capsys.readouterr().out)
  assert payload['package'] == 'verify-demo-1.0'
  assert payload['reproducible'] is True
  assert 'out' in payload['outputs']
