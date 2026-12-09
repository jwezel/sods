from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.text import Text
from sods.core.values import Map
from sods.profile.errors import ProfileError
from sods.profile.manifest import Manifest, ManifestEntry
from sods.store.store import LocalStore
from sods.system import OperatingSystem, Service, system_store_path


def test_system_store_path_contains_configuration(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    output = store.add_text_to_store('pkg-output', b'pkg')
    manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))
    operating_system = OperatingSystem(
      hostname='demo',
      timezone='Europe/Berlin',
      locale='C.UTF-8',
      services=(Service('greet', Text('/bin/echo hello')),),
    )
    path = system_store_path(store, operating_system, manifest)
    assert store.is_valid_path(path)
    root = Path(path.path)
    assert (root / 'etc/hostname').read_text().strip() == 'demo'
    assert (root / 'etc/timezone').read_text().strip() == 'Europe/Berlin'
    services = json.loads((root / 'etc/sods/services.json').read_text())
    assert services['services'][0]['name'] == 'greet'
    assert output in store.references(path)
    assert store.verify() == ()


def test_system_validation() -> None:
  with pytest.raises(ProfileError):
    OperatingSystem('bad/name')
  service = Service('greet', Text('/bin/echo'))
  with pytest.raises(ProfileError):
    OperatingSystem('demo', services=(service, service))


def test_system_cli_build(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  config = tmp_path / 'system.py'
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
  assert (
    main(
      [
        'system',
        'build',
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
        str(config),
      ]
    )
    == 0
  )
  path = Path(capsys.readouterr().out.strip())
  assert (path / 'etc/hostname').read_text().strip() == 'cli'
