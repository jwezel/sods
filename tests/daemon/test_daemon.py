from __future__ import annotations

import shutil
import socket
import stat
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import sha256
from sods.core.storepath import StorePath, text_path
from sods.core.text import Text
from sods.core.values import Map
from sods.daemon.client import DaemonStore
from sods.daemon.errors import DaemonError
from sods.daemon.server import DaemonServer
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.pkgs.buildsystems import trivial_build_system
from sods.pkgs.package import Package
from sods.profile.profile import ProfileManager
from sods.store.nar import dump_string
from sods.store.store import LocalStore


@pytest.fixture
def daemon(tmp_path: Path) -> Iterator[tuple[LocalStore, DaemonStore, DaemonServer]]:
  store_dir = tmp_path / 'store'
  store = LocalStore(str(store_dir), tmp_path / 'db.sqlite', cross_thread=True)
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
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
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


def test_bind_refuses_a_live_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  _, _, server = daemon
  other = DaemonServer(server.store, server.socket_path)
  try:
    with pytest.raises(DaemonError, match='already listening'):
      other.start()
  finally:
    other.shutdown()


def test_bind_replaces_a_stale_socket(tmp_path: Path) -> None:
  socket_path = tmp_path / 'socket'
  stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
  stale.bind(str(socket_path))
  stale.close()
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    server = DaemonServer(store, socket_path)
    server.bind()
    assert socket_path.exists()
    server.shutdown()
    assert not socket_path.exists()


def test_bind_refuses_a_non_socket(tmp_path: Path) -> None:
  socket_path = tmp_path / 'socket'
  socket_path.write_text('not a socket', encoding='utf-8')
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    server = DaemonServer(store, socket_path)
    with pytest.raises(DaemonError, match='non-socket'):
      server.bind()
  assert socket_path.read_text(encoding='utf-8') == 'not a socket'


def test_shutdown_does_not_remove_a_replacement_socket(tmp_path: Path) -> None:
  socket_path = tmp_path / 'socket'
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    server = DaemonServer(store, socket_path)
    server.bind()
    socket_path.unlink()
    replacement = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    replacement.bind(str(socket_path))
    try:
      server.shutdown()
      assert socket_path.exists()
    finally:
      replacement.close()
      socket_path.unlink()


def test_shutdown_while_a_client_is_idle(tmp_path: Path) -> None:
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    server = DaemonServer(store, tmp_path / 'socket', connection_timeout=0.2)
    server.start()
    idle = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    idle.connect(str(server.socket_path))
    idle.sendall(b'{"op":"store_dir"')
    try:
      server.shutdown()
    finally:
      idle.close()
    assert server._thread is not None
    assert not server._thread.is_alive()
    assert not server.socket_path.exists()


def test_long_operation_uses_the_operation_timeout(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  store, _, server = daemon
  original = store.add_path_to_store

  def slow(
    name: str,
    source: Path,
    *,
    recursive: bool = True,
    references: frozenset[StorePath] | None = None,
  ) -> StorePath:
    time.sleep(0.3)
    return original(name, source, recursive=recursive, references=references)

  monkeypatch.setattr(store, 'add_path_to_store', slow)
  source = tmp_path / 'source'
  source.mkdir()
  (source / 'data').write_text('data', encoding='utf-8')
  client = DaemonStore(server.socket_path, timeout=0.1, operation_timeout=5)
  path = client.add_path_to_store('slow-source', source)
  assert client.is_valid_path(path)


def test_quick_operation_times_out(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  store, _, server = daemon
  original = store.is_valid_path

  def slow(path: StorePath) -> bool:
    time.sleep(0.3)
    return original(path)

  monkeypatch.setattr(store, 'is_valid_path', slow)
  client = DaemonStore(server.socket_path, timeout=0.1, operation_timeout=5)
  probe = text_path('timeout', sha256(b'timeout'), store_dir=store.store_dir)
  with pytest.raises(DaemonError, match='cannot reach daemon'):
    client.is_valid_path(probe)


def test_malformed_response_is_reported_as_daemon_error(tmp_path: Path) -> None:
  socket_path = tmp_path / 'fake-socket'
  responses = (
    b'{"ok": true, "value": "/sods/store"}\n',
    b'{"ok": true, "value": {"references": []}}\n',
  )
  listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
  listener.bind(str(socket_path))
  listener.listen(len(responses))

  def serve() -> None:
    try:
      for response in responses:
        connection, _ = listener.accept()
        with connection:
          connection.recv(65536)
          connection.sendall(response)
    finally:
      listener.close()

  thread = threading.Thread(target=serve, daemon=True)
  thread.start()
  try:
    client = DaemonStore(socket_path)
    path = StorePath.parse(f'/sods/store/{"0" * 32}-thing', '/sods/store')
    with pytest.raises(DaemonError, match='invalid path info response'):
      client.query_path_info(path)
  finally:
    thread.join(timeout=5)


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


@pytest.mark.skipif(shutil.which('bwrap') is None, reason='bubblewrap is required')
def test_build_cli_uses_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  store, client, server = daemon
  graph = DerivationGraph(store.store_dir)
  derivation = Derivation(
    'daemon-cli-build',
    'x86_64-linux',
    Text('/bin/sh'),
    args=(Text('-c'), Text('mkdir -p "$out"; printf cli > "$out/data"')),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(derivation)
  drv_path = graph.write_drv(client, derivation)
  assert (
    main(
      [
        'build',
        '--daemon-socket',
        str(server.socket_path),
        '--log-dir',
        str(tmp_path / 'log'),
        str(drv_path.path),
      ]
    )
    == 0
  )
  output = capsys.readouterr().out.splitlines()
  assert output[0].startswith('out ')
  built = Path(output[0].split(' ', 1)[1])
  assert (built / 'data').read_text() == 'cli'
  assert client.verify() == ()


def test_manage_cli_uses_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  _, client, server = daemon
  path = client.add_text_to_store('daemon-gc', b'daemon-gc')
  arguments = [
    '--daemon-socket',
    str(server.socket_path),
    '--state-dir',
    str(tmp_path / 'state'),
    '--profile',
    'test',
  ]
  assert main(['gc', '--all', *arguments]) == 0
  assert not client.is_valid_path(path)
  captured = capsys.readouterr()
  assert str(path) in captured.out


@pytest.mark.skipif(shutil.which('bwrap') is None, reason='bubblewrap is required')
def test_install_cli_uses_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
  capsys: pytest.CaptureFixture[str],
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  store, client, server = daemon
  package = Package(
    'daemon-trivial',
    '1.0',
    build_system=trivial_build_system,
    env=Map.of(SODS_TRIVIAL_TEXT=Text('via-daemon')),
    impure_host_toolchain=True,
  )
  monkeypatch.setattr('sods.cli.manage.package_by_name', lambda name: package)
  assert (
    main(
      [
        'install',
        '--daemon-socket',
        str(server.socket_path),
        '--state-dir',
        str(tmp_path / 'state'),
        '--profile',
        'demo',
        '--log-dir',
        str(tmp_path / 'log'),
        'daemon-trivial',
      ]
    )
    == 0
  )
  assert 'generation 1' in capsys.readouterr().out
  manager = ProfileManager(
    'demo', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  current = manager.current()
  assert current is not None
  assert client.is_valid_path(current[2])
  assert (Path(current[2].path) / 'text').read_text().strip() == 'via-daemon'
  assert manager.gc_roots() == frozenset({current[2]})


def test_daemon_socket_rejects_a_mismatched_store_dir(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  _, _, server = daemon
  assert (
    main(
      [
        'store',
        '--daemon-socket',
        str(server.socket_path),
        '--store-dir',
        str(tmp_path / 'other-store'),
        'paths',
      ]
    )
    == 1
  )
  assert 'does not match the daemon store' in capsys.readouterr().err


def test_daemon_socket_rejects_a_database_override(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  tmp_path: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  _, _, server = daemon
  assert (
    main(
      [
        'store',
        '--daemon-socket',
        str(server.socket_path),
        '--db',
        str(tmp_path / 'other.sqlite'),
        'paths',
      ]
    )
    == 1
  )
  assert 'the daemon owns its database' in capsys.readouterr().err


def test_daemon_socket_accepts_a_matching_store_dir(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  store, _, server = daemon
  assert (
    main(
      [
        'store',
        '--daemon-socket',
        str(server.socket_path),
        '--store-dir',
        store.store_dir,
        'paths',
      ]
    )
    == 0
  )


def test_daemon_socket_rejects_an_empty_path(
  capsys: pytest.CaptureFixture[str],
) -> None:
  assert main(['store', '--daemon-socket', '', 'paths']) == 1
  assert '--daemon-socket requires a socket path' in capsys.readouterr().err


def test_store_cli_uses_the_daemon(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  capsys: pytest.CaptureFixture[str],
) -> None:
  _, client, server = daemon
  assert (
    main(
      [
        'store',
        '--daemon-socket',
        str(server.socket_path),
        'add-text',
        'rpc-text',
        '--name',
        'rpc',
      ]
    )
    == 0
  )
  path = StorePath.parse(capsys.readouterr().out.strip(), client.store_dir)
  assert client.is_valid_path(path)
  assert main(['store', '--daemon-socket', str(server.socket_path), 'paths']) == 0
  assert str(path) in capsys.readouterr().out
  assert main(['store', '--daemon-socket', str(server.socket_path), 'verify']) == 0


def test_daemon_shortcut_uses_the_default_socket(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  from sods.store.layout import default_socket_path

  monkeypatch.setenv('SODS_STATE_DIR', str(tmp_path / 'state'))
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    server = DaemonServer(store, default_socket_path())
    server.start()
    try:
      client = DaemonStore(server.socket_path)
      path = client.add_text_to_store('default-socket', b'value')
      assert main(['store', '--daemon', 'paths']) == 0
      assert str(path) in capsys.readouterr().out
    finally:
      server.shutdown()


def test_daemon_shortcut_conflicts_with_socket(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
  capsys: pytest.CaptureFixture[str],
) -> None:
  _, _, server = daemon
  assert (
    main(
      [
        'store',
        '--daemon',
        '--daemon-socket',
        str(server.socket_path),
        'paths',
      ]
    )
    == 1
  )
  assert 'mutually exclusive' in capsys.readouterr().err
