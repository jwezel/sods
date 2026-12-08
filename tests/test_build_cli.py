from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.store.store import LocalStore

pytestmark = pytest.mark.skipif(
  shutil.which('bwrap') is None, reason='bubblewrap is required'
)

SYSTEM = 'x86_64-linux'


def test_build_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  store_dir = tmp_path / 'store'
  db_path = tmp_path / 'db.sqlite'
  log_dir = tmp_path / 'log'

  with LocalStore(str(store_dir), db_path) as store:
    derivation = Derivation(
      'cli-build',
      SYSTEM,
      Text('/bin/sh'),
      args=(Text('-c'), Text('mkdir -p "$out"; printf cli > "$out/data"')),
      impure_host_toolchain=True,
      substitutable=False,
    )
    graph = DerivationGraph(store.store_dir)
    graph.add(derivation)
    drv_path = graph.write_drv(store, derivation)

  arguments = [
    'build',
    '--store-dir',
    str(store_dir),
    '--db',
    str(db_path),
    '--log-dir',
    str(log_dir),
    str(drv_path.path),
  ]
  assert main(arguments) == 0
  output_lines = capsys.readouterr().out.splitlines()
  assert output_lines[0].startswith('out ')
  built_path = Path(output_lines[0].split(' ', 1)[1])

  with LocalStore(str(store_dir), db_path) as store:
    path = StorePath.parse(str(built_path), store.store_dir)
    info = store.query_path_info(path)
    assert info is not None
    assert (built_path / 'data').read_text() == 'cli'

  assert main([*arguments[:-1], '--check', str(drv_path.path)]) == 0
