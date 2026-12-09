from __future__ import annotations

import shutil
import socket
import stat
from collections.abc import Iterator
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import sha256
from sods.core.storepath import StorePath, text_path
from sods.core.text import Text
from sods.daemon.client import DaemonStore
from sods.daemon.server import DaemonServer
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.store.nar import dump_string
from sods.store.store import LocalStore


@pytest.fixture
def daemon(tmp_path: Path) -> Iterator[tuple[LocalStore, DaemonStore, DaemonServer]]:
  store_dir = tmp_path / 'store'
  store = LocalStore(str(store_dir), tmp_path / 'db.sqlite')
  server = DaemonServer(store, tmp_path / 'socket')
  server.start()
  client = DaemonStore(server.socket_path)
  try:
    yield store, client, server
  finally:
    client.close()
    server.shutdown()
    store.close()


def test_store_operations_over_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  store, client, server = daemon
  assert client.store_dir == store.store_dir
  assert stat.S_IMODE(server.socket_path.stat().st_mode) == 0o600

  path = client.add_text_to_store('over-rpc', b'over-rpc')
  assert client.is_valid_path(path)
  assert Path(path.path).read_bytes() == b'over-rpc'
  info = client.query_path_info(path)
  assert info is not None
  assert info.nar_hash == sha256(dump_string(b'over-rpc'))
  assert client.query_all_valid_paths() == frozenset({path})
  assert client.verify() == ()

  dependency = client.add_text_to_store('dependency', b'dependency')
  dependent = client.add_text_to_store(
    'dependent', f'dep={dependency}', references=[dependency]
  )
  assert client.references(dependent) == frozenset({dependency})
  assert client.referrers(dependency) == frozenset({dependent})
  assert client.closure([dependent]) == frozenset({dependency, dependent})

  result = client.collect_garbage([dependent, path])
  assert result.removed == ()
  result = client.collect_garbage([], collect_all=True)
  assert set(result.removed) == {dependency, dependent, path}


def test_malformed_requests_do_not_kill_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  store, client, server = daemon
  bodies = (
    b'[]\n',
    b'"text"\n',
    b'{not json}\n',
    b'{"op":"add_text_to_store"}\n',
  )
  for body in bodies:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
      connection.connect(str(server.socket_path))
      connection.sendall(body)
      assert connection.recv(4096)
  assert server._thread is not None
  assert server._thread.is_alive()
  assert client.store_dir == store.store_dir


def test_idle_client_does_not_block_the_daemon(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    server = DaemonServer(store, tmp_path / 'socket', connection_timeout=0.2)
    server.start()
    idle = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    idle.connect(str(server.socket_path))
    idle.sendall(b'{"op":"store_dir"')
    try:
      client = DaemonStore(server.socket_path, timeout=5)
      assert client.store_dir == store.store_dir
    finally:
      idle.close()
      server.shutdown()


def test_daemon_cli_reports_bind_failure(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  socket_path = tmp_path / ('d' * 60) / ('e' * 60) / 'socket'
  assert (
    main(
      [
        'daemon',
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
        '--socket',
        str(socket_path),
      ]
    )
    == 1
  )
  captured = capsys.readouterr()
  assert 'listening' not in captured.out
  assert captured.err.startswith('sods:')
  assert 'cannot bind daemon socket' in captured.err


def test_register_paths_over_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  store, client, _ = daemon
  path = text_path('registered-over-rpc', sha256(b'payload'), store_dir=store.store_dir)
  Path(path.path).write_bytes(b'payload')
  info = client.register_paths([(path, frozenset())])[0]
  assert info.path == path
  assert client.is_valid_path(path)
  assert client.verify() == ()


@pytest.mark.skipif(shutil.which('bwrap') is None, reason='bubblewrap is required')
def test_build_engine_over_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
) -> None:
  store, client, _ = daemon
  graph = DerivationGraph(client.store_dir)
  derivation = Derivation(
    'daemon-build',
    'x86_64-linux',
    Text('/bin/sh'),
    args=(Text('-c'), Text('mkdir -p "$out"; printf daemon > "$out/data"')),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(derivation)
  engine = BuildEngine(client, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  assert (Path(result.outputs['out'].path) / 'data').read_text() == 'daemon'
  assert client.verify() == ()
  info = client.query_path_info(result.outputs['out'])
  assert info is not None
  assert info.deriver is not None
  assert client.is_valid_path(info.deriver)
