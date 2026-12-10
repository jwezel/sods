from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.errors import SodsError
from sods.core.hashing import sha256
from sods.core.storepath import StorePath
from sods.daemon.client import DaemonStore
from sods.daemon.copy import copy_paths
from sods.daemon.errors import DaemonError
from sods.daemon.server import DaemonServer
from sods.store.nar import dump_path, dump_string, remove_path
from sods.store.store import LocalStore, PathInfo


@pytest.fixture
def daemon(
  tmp_path: Path,
) -> Iterator[tuple[LocalStore, DaemonStore, DaemonServer]]:
  store = LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True)
  server = DaemonServer(store, tmp_path / 'socket', log_dir=tmp_path / 'daemon-log')
  server.start()
  client = DaemonStore(server.socket_path)
  try:
    yield store, client, server
  finally:
    client.close()
    server.shutdown()
    store.close()


def test_daemon_exports_and_imports_nar(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  _, client, _ = daemon
  path = client.add_text_to_store('exported', b'payload')
  assert client.export_nar(path) == dump_path(Path(path.path))

  imported_path = StorePath('0' * 32, 'imported', client.store_dir)
  info = client.import_nar(imported_path, dump_string(b'imported'), frozenset())
  assert info.path == imported_path
  assert client.is_valid_path(imported_path)
  assert Path(imported_path.path).read_text() == 'imported'
  assert client.verify() == ()

  missing = StorePath('1' * 32, 'missing', client.store_dir)
  with pytest.raises(DaemonError, match='not valid'):
    client.export_nar(missing)


class FakeSource:
  '''A source store backed by saved NARs, for copy tests.'''

  def __init__(
    self,
    store_dir: str,
    infos: dict[StorePath, PathInfo],
    nars: dict[StorePath, bytes],
  ) -> None:
    self.store_dir = store_dir
    self.infos = infos
    self.nars = nars

  def is_valid_path(self, path: StorePath) -> bool:
    return path in self.infos

  def query_path_info(self, path: StorePath) -> PathInfo | None:
    return self.infos.get(path)

  def export_nar(self, path: StorePath) -> bytes:
    return self.nars[path]


def _seed(store_dir: Path, db: Path) -> tuple[
  StorePath,
  StorePath,
  dict[StorePath, PathInfo],
  dict[StorePath, bytes],
]:
  with LocalStore(str(store_dir), db) as store:
    dependency = store.add_text_to_store('dependency', b'dependency')
    dependent = store.add_text_to_store(
      'dependent', f'dep={dependency}', references=[dependency]
    )
    infos: dict[StorePath, PathInfo] = {}
    nars: dict[StorePath, bytes] = {}
    for path in (dependency, dependent):
      info = store.query_path_info(path)
      assert info is not None
      infos[path] = info
      nars[path] = store.export_nar(path)
  return dependency, dependent, infos, nars


def test_copy_paths_imports_dependencies_first(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  dependency, dependent, infos, nars = _seed(store_dir, tmp_path / 'seed.sqlite')
  remove_path(store_dir)

  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    source = FakeSource(str(store_dir), infos, nars)
    copied = copy_paths(source, target, [dependent])
    assert copied == (dependency, dependent)
    assert target.is_valid_path(dependency)
    assert target.is_valid_path(dependent)
    assert target.verify() == ()


def test_copy_paths_uses_the_daemon_transport(
  daemon: tuple[LocalStore, DaemonStore, DaemonServer],
) -> None:
  _, client, _ = daemon
  dependency = client.add_text_to_store('dependency', b'dependency')
  dependent = client.add_text_to_store(
    'dependent', f'dep={dependency}', references=[dependency]
  )

  class FakeTarget:
    store_dir = client.store_dir

    def __init__(self) -> None:
      self.valid: set[StorePath] = set()
      self.imported: list[StorePath] = []

    def is_valid_path(self, path: StorePath) -> bool:
      return path in self.valid

    def import_nar(
      self,
      path: StorePath,
      nar: bytes,
      references: Iterable[StorePath],
      *,
      deriver: StorePath | None = None,
    ) -> PathInfo:
      self.valid.add(path)
      self.imported.append(path)
      return PathInfo(
        path=path,
        nar_hash=sha256(nar),
        nar_size=len(nar),
        deriver=deriver,
        references=frozenset(references),
        registration_time=0,
        ultimate=True,
      )

  target = FakeTarget()
  copied = copy_paths(client, target, [dependent])
  assert copied == (dependency, dependent)
  assert target.imported == [dependency, dependent]


def test_copy_paths_rejects_a_store_mismatch(tmp_path: Path) -> None:
  _, _, infos, nars = _seed(tmp_path / 'source', tmp_path / 'seed.sqlite')
  with LocalStore(str(tmp_path / 'target'), tmp_path / 'target.sqlite') as target:
    source = FakeSource(str(tmp_path / 'source'), infos, nars)
    with pytest.raises(SodsError, match='differ'):
      copy_paths(source, target, [])


def test_copy_cli(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  store_dir = tmp_path / 'store'
  _, dependent, infos, nars = _seed(store_dir, tmp_path / 'seed.sqlite')
  remove_path(store_dir)
  target = LocalStore(str(store_dir), tmp_path / 'target.sqlite')
  source = FakeSource(str(store_dir), infos, nars)

  class SourceContext:
    def __enter__(self) -> FakeSource:
      return source

    def __exit__(self, *arguments: object) -> None:
      return None

  class TargetContext:
    def __enter__(self) -> LocalStore:
      return target

    def __exit__(self, *arguments: object) -> None:
      return None

  monkeypatch.setattr('sods.cli.copy.DaemonStore', lambda socket: SourceContext())
  monkeypatch.setattr('sods.cli.copy.LocalStore', lambda store_dir, db: TargetContext())
  try:
    assert (
      main(
        [
          'copy',
          '--from-socket',
          'unused',
          '--store-dir',
          str(store_dir),
          '--db',
          str(tmp_path / 'target.sqlite'),
          str(dependent),
        ]
      )
      == 0
    )
    assert target.is_valid_path(dependent)
    assert str(dependent) in capsys.readouterr().out
  finally:
    target.close()
