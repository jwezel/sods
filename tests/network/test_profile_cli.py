'''Profile transaction smoke test through the real CLI and a real build.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from sods.cli.main import main

pytestmark = [pytest.mark.network, pytest.mark.slow]


@pytest.mark.skipif(shutil.which('bwrap') is None, reason='bubblewrap is required')
def test_install_upgrade_rollback_gc(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  common = [
    '--store-dir',
    str(tmp_path / 'store'),
    '--db',
    str(tmp_path / 'db.sqlite'),
    '--state-dir',
    str(tmp_path / 'state'),
    '--profile',
    'demo',
    '--log-dir',
    str(tmp_path / 'log'),
  ]
  assert main(['install', *common, 'hello']) == 0
  assert 'generation 1' in capsys.readouterr().out

  assert main(['upgrade', *common]) == 0
  assert 'generation 2' in capsys.readouterr().out

  assert main(['roll-back', *common]) == 0
  assert 'generation 1' in capsys.readouterr().out

  assert main(['gc', *common]) == 0
  assert main(['list-generations', *common]) == 0
  listing = capsys.readouterr().out
  assert '* 1' in listing
  assert ' 2' in listing
