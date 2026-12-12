from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import Map
from sods.daemon.client import DaemonStore
from sods.daemon.server import DaemonServer
from sods.pkgs.package import Package
from sods.profile.errors import ProfileError
from sods.profile.manifest import Manifest, ManifestEntry
from sods.store.store import LocalStore
from sods.system import (
  OperatingSystem,
  Service,
  ordered_services,
  root_system_path,
  system_store_path,
)


def test_system_store_path_contains_configuration(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    output = store.add_text_to_store('pkg-output', b'pkg')
    manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))
    operating_system = OperatingSystem(
      hostname='demo',
      timezone='Europe/Berlin',
      locale='C.UTF-8',
      services=(Service('greet', Text('/bin/echo hello'), restart=True),),
    )
    path = system_store_path(store, operating_system, manifest)
    assert store.is_valid_path(path)
    root = Path(path.path)
    assert (root / 'etc/hostname').read_text().strip() == 'demo'
    assert (root / 'etc/timezone').read_text().strip() == 'Europe/Berlin'
    services = json.loads((root / 'etc/sods/services.json').read_text())
    assert services['services'][0]['name'] == 'greet'
    assert services['services'][0]['restart'] is True
    assert (root / 'etc/sods/services').read_text().strip() == (
      '1|greet|1|/bin/echo hello'
    )
    assert output in store.references(path)
    assert store.verify() == ()

    link = root_system_path(tmp_path / 'state', operating_system, path)
    assert link == tmp_path / 'state' / 'gcroots' / 'system-demo'
    assert link.readlink() == Path(path.path)


def test_service_dependencies_are_ordered() -> None:
  base = Service('base', Text('/bin/true'))
  app = Service('app', Text('/bin/true'), requires=('base',))
  assert [service.name for service in ordered_services((app, base))] == [
    'base',
    'app',
  ]


def test_unknown_service_dependency_is_rejected() -> None:
  service = Service('app', Text('/bin/true'), requires=('missing',))
  with pytest.raises(ProfileError, match='unknown service dependencies'):
    OperatingSystem('demo', services=(service,))


def test_service_dependency_cycle_is_rejected() -> None:
  first = Service('first', Text('/bin/true'), requires=('second',))
  second = Service('second', Text('/bin/true'), requires=('first',))
  with pytest.raises(ProfileError, match='cycle'):
    OperatingSystem('demo', services=(first, second))


def test_system_validation() -> None:
  with pytest.raises(ProfileError):
    OperatingSystem('bad/name')
  with pytest.raises(ProfileError):
    OperatingSystem('bad\nname')
  service = Service('greet', Text('/bin/echo'))
  with pytest.raises(ProfileError):
    OperatingSystem('demo', services=(service, service))
  package = Package('demo', '1.0')
  with pytest.raises(ProfileError):
    OperatingSystem('demo', packages=(package, package))


def test_system_rejects_manifest_that_omits_packages(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    operating_system = OperatingSystem('demo', packages=(Package('demo', '1.0'),))
    with pytest.raises(ProfileError, match='does not match packages'):
      system_store_path(store, operating_system, Manifest())


def test_system_accepts_matching_manifest(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    output = store.add_text_to_store('demo', b'demo')
    manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))
    operating_system = OperatingSystem('demo', packages=(Package('demo', '1.0'),))
    path = system_store_path(store, operating_system, manifest)
    assert output in store.references(path)


def test_system_cli_build(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  config = tmp_path / 'system.py'
  state_dir = tmp_path / 'state'
  config.write_text(
    'from sods.core.text import Text\n'
    'from sods.system import OperatingSystem, Service\n'
    '\n'
    'OS = OperatingSystem(\n'
    "    hostname='cli',\n"
    "    services=(Service('greet', Text('/bin/echo hello')),),\n"
    ')\n',
    encoding='utf-8',
  )
  arguments = [
    '--store-dir',
    str(tmp_path / 'store'),
    '--db',
    str(tmp_path / 'db.sqlite'),
    '--state-dir',
    str(state_dir),
  ]
  assert main(['system', 'build', *arguments, str(config)]) == 0
  path = Path(capsys.readouterr().out.strip())
  assert (path / 'etc/hostname').read_text().strip() == 'cli'
  root = state_dir / 'gcroots' / 'system-cli'
  assert root.readlink() == path
  assert main(['gc', *arguments]) == 0
  assert path.exists()


def test_system_cli_uses_the_daemon(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  config = tmp_path / 'system.py'
  config.write_text(
    'from sods.system import OperatingSystem\n' "OS = OperatingSystem('rpc')\n",
    encoding='utf-8',
  )
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    server = DaemonServer(store, tmp_path / 'socket')
    server.start()
    try:
      client = DaemonStore(server.socket_path)
      assert (
        main(
          [
            'system',
            'build',
            '--daemon-socket',
            str(server.socket_path),
            '--state-dir',
            str(tmp_path / 'state'),
            str(config),
          ]
        )
        == 0
      )
      path = Path(capsys.readouterr().out.strip())
      info = client.query_path_info(StorePath.parse(str(path), client.store_dir))
      assert info is not None
      assert (path / 'etc/hostname').read_text().strip() == 'rpc'
    finally:
      server.shutdown()


def test_system_cli_reports_config_errors(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  config = tmp_path / 'bad.py'
  config.write_text('OS = (\n', encoding='utf-8')
  assert (
    main(
      [
        'system',
        'build',
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
        '--state-dir',
        str(tmp_path / 'state'),
        str(config),
      ]
    )
    == 1
  )
  captured = capsys.readouterr()
  assert captured.out == ''
  assert captured.err.startswith('sods: cannot evaluate')
