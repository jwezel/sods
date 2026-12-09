'''Network oracle for the PyPI importer.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import json

import pytest

from sods.cli.main import main

pytestmark = pytest.mark.network


def test_import_attrs_from_pypi(capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['import', 'pypi', 'attrs', '--json']) == 0
  data = json.loads(capsys.readouterr().out)
  assert data['project'].lower() == 'attrs'
  assert data['package'] == 'python-attrs'
  assert data['version']
  assert len(str(data['sha256_hex'])) == 64
  assert str(data['url']).startswith('https://')
