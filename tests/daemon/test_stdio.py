from __future__ import annotations

import shutil
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.daemon.command import CommandStore
from sods.daemon.copy import copy_paths
from sods.drv.canonical import drv_bytes
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.store.nar import dump_path, dump_string
from sods.store.store import LocalStore


def _builder(tmp_path: Path, store_dir: Path, db: Path) -> CommandStore:
  return CommandStore(
    [
      sys.executable,
      '-m',
      'sods',
      'builder',
      '--stdio',
      '--store-dir',
      str(store_dir),
      '--db',
      str(db),
      '--log-dir',
      str(tmp_path / 'log'),
    ]
  )


def _nested_bwrap_available() -> bool:
  if shutil.which('bwrap') is None:
    return False
  try:
    completed = subprocess.run(
      [
        'bwrap',
        '--bind',
        '/',
        '/',
        '--',
        'bwrap',
        '--unshare-all',
        '--die-with-parent',
        '--bind',
        '/',
        '/',
        'true',
      ],
      stdout=subprocess.DEVNULL,
      stderr=subprocess.DEVNULL,
      check=False,
      timeout=10,
    )
  except (OSError, subprocess.TimeoutExpired):
    return False
  return completed.returncode == 0


NESTED_BWRAP = _nested_bwrap_available()


def test_command_store_queries_build_and_nar(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  client = _builder(tmp_path, store_dir, tmp_path / 'db.sqlite')
  try:
    path = client.add_text_to_store('stdio', b'stdio')
    assert client.is_valid_path(path)
    assert client.export_nar(path) == dump_path(Path(path.path))

    imported = StorePath('0' * 32, 'imported', client.store_dir)
    client.import_nar(imported, dump_string(b'imported'), frozenset())
    assert client.is_valid_path(imported)
    assert Path(imported.path).read_text() == 'imported'

    graph = DerivationGraph(client.store_dir)
    derivation = Derivation(
      'stdio-build',
      'x86_64-linux',
      Text('/bin/sh'),
      args=(Text('-c'), Text('mkdir -p "$out"; printf stdio > "$out/data"')),
      impure_host_toolchain=True,
      substitutable=False,
    )
    graph.add(derivation)
    drv_path = graph.write_drv(client, derivation)
    result = client.build(drv_path)
    assert (Path(result.outputs['out'].path) / 'data').read_text() == 'stdio'
  finally:
    client.close()


@pytest.mark.skipif(not NESTED_BWRAP, reason='nested bubblewrap is not permitted')
def test_build_and_copy_over_stdio(tmp_path: Path) -> None:
  store_path = tmp_path / 'store'
  remote_store = tmp_path / 'remote-store'
  remote_store.mkdir()
  command = [
    'bwrap',
    '--bind',
    '/',
    '/',
    '--bind',
    str(remote_store),
    str(store_path),
    '--',
    sys.executable,
    '-m',
    'sods',
    'builder',
    '--stdio',
    '--store-dir',
    str(store_path),
    '--db',
    str(tmp_path / 'remote.sqlite'),
    '--log-dir',
    str(tmp_path / 'remote-log'),
  ]
  client = CommandStore(command)
  try:
    assert client.store_dir == str(store_path)
    graph = DerivationGraph(client.store_dir)
    derivation = Derivation(
      'stdio-remote',
      'x86_64-linux',
      Text('/bin/sh'),
      args=(Text('-c'), Text('mkdir -p "$out"; printf remote > "$out/data"')),
      impure_host_toolchain=True,
      substitutable=False,
    )
    graph.add(derivation)
    drv_path = graph.write_drv(client, derivation)
    result = client.build(drv_path)
    output = result.outputs['out']

    with LocalStore(str(store_path), tmp_path / 'local.sqlite') as target:
      copied = copy_paths(client, target, [output])
      assert copied == (output,)
      assert (Path(output.path) / 'data').read_text() == 'remote'
      assert target.verify() == ()
  finally:
    client.close()


@pytest.mark.skipif(not NESTED_BWRAP, reason='nested bubblewrap is not permitted')
def test_build_and_copy_cli_over_stdio(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  store_path = tmp_path / 'store'
  remote_store = tmp_path / 'remote-store'
  remote_store.mkdir()
  command = [
    'bwrap',
    '--bind',
    '/',
    '/',
    '--bind',
    str(remote_store),
    str(store_path),
    '--',
    sys.executable,
    '-m',
    'sods',
    'builder',
    '--stdio',
    '--store-dir',
    str(store_path),
    '--db',
    str(tmp_path / 'remote.sqlite'),
    '--log-dir',
    str(tmp_path / 'remote-log'),
  ]
  graph = DerivationGraph(str(store_path))
  derivation = Derivation(
    'stdio-cli',
    'x86_64-linux',
    Text('/bin/sh'),
    args=(Text('-c'), Text('mkdir -p "$out"; printf cli > "$out/data"')),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(derivation)
  outputs = graph.output_paths(derivation)
  drv_file = tmp_path / 'build.drv'
  drv_file.write_bytes(
    drv_bytes(derivation, {name: str(path) for name, path in outputs.items()})
  )

  assert main(['build', '--builder-command', shlex.join(command), str(drv_file)]) == 0
  built = capsys.readouterr().out.splitlines()[0].split(' ', 1)[1]
  output = Path(built)

  assert (
    main(
      [
        'copy',
        '--from-command',
        shlex.join(command),
        '--store-dir',
        str(store_path),
        '--db',
        str(tmp_path / 'copy.sqlite'),
        str(output),
      ]
    )
    == 0
  )
  assert str(output) in capsys.readouterr().out
  with LocalStore(str(store_path), tmp_path / 'copy.sqlite') as target:
    assert target.is_valid_path(StorePath.parse(str(output), target.store_dir))
    assert (output / 'data').read_text() == 'cli'
    assert target.verify() == ()
