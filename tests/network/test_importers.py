'''Network oracles for the index importers.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import json

import pytest

from sods.cli.main import main

pytestmark = pytest.mark.network


def test_import_serde_from_crates_io(capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['import', 'crates', 'serde', '--json']) == 0
  data = json.loads(capsys.readouterr().out)
  assert data['package'] == 'rust-serde'
  assert data['crate'] == 'serde'
  assert data['version']
  assert len(str(data['sha256_hex'])) == 64
  assert str(data['url']).startswith('https://')


def test_import_aeson_from_hackage(capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['import', 'hackage', 'aeson', '--json']) == 0
  data = json.loads(capsys.readouterr().out)
  assert data['package'] == 'ghc-aeson'
  assert data['hackage'] == 'aeson'
  assert data['version']
  assert len(str(data['sha256_hex'])) == 64
  assert str(data['url']).startswith('https://hackage.haskell.org/')
