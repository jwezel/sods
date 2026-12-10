from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import Hash
from sods.importers.crates import (
  default_package_name,
  package_from_release,
  release_from_index,
  render_package,
)
from sods.pkgs.errors import PackageError

PAYLOAD: dict[str, object] = {
  'crate': {
    'name': 'demo',
    'max_stable_version': '1.2.0',
    'description': 'Demo crate',
    'homepage': 'https://example.test/demo',
    'repository': 'https://example.test/demo.git',
    'license': 'MIT',
  },
  'versions': [
    {
      'num': '1.1.0',
      'dl_path': '/api/v1/crates/demo/1.1.0/download',
      'checksum': 'aa' * 32,
    },
    {
      'num': '1.2.0',
      'dl_path': 'https://files.test/demo-1.2.0.crate',
      'checksum': 'bb' * 32,
      'license': 'MIT',
    },
  ],
}


def test_release_from_index_selects_the_stable_version() -> None:
  release = release_from_index(PAYLOAD)
  assert release.name == 'demo'
  assert release.version == '1.2.0'
  assert release.url == 'https://files.test/demo-1.2.0.crate'
  assert release.sha256 == Hash.from_hex('bb' * 32)
  assert release.summary == 'Demo crate'
  assert release.home_page == 'https://example.test/demo'
  assert release.license == 'MIT'


def test_release_from_index_honours_version() -> None:
  release = release_from_index(PAYLOAD, version='1.1.0')
  assert release.version == '1.1.0'
  assert release.url == 'https://crates.io/api/v1/crates/demo/1.1.0/download'
  assert release.sha256 == Hash.from_hex('aa' * 32)


def test_release_from_index_rejects_a_missing_version() -> None:
  with pytest.raises(PackageError, match='no crates.io release'):
    release_from_index(PAYLOAD, version='9.9.9')


def test_package_from_release() -> None:
  release = release_from_index(PAYLOAD)
  value = package_from_release(release)
  assert value.name == 'rust-demo'
  assert value.version == '1.2.0'
  assert value.source is not None
  assert value.source.url == release.url
  assert value.source.sha256 == release.sha256
  assert value.build_system.name == 'cargo-build-system'
  assert value.impure_host_toolchain
  assert value.synopsis == 'Demo crate'
  assert default_package_name('serde_json') == 'rust-serde_json'


def test_render_package() -> None:
  text = render_package(package_from_release(release_from_index(PAYLOAD)))
  assert 'rust_demo = package(' in text
  assert 'cargo_build_system' in text
  assert "version='1.2.0'" in text


def _local_index(tmp_path: Path) -> Path:
  index = tmp_path / 'index'
  target = index / 'api' / 'v1' / 'crates' / 'demo'
  target.parent.mkdir(parents=True)
  target.write_text(json.dumps(PAYLOAD), encoding='utf-8')
  return index


def test_cli_uses_a_local_index(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  index = _local_index(tmp_path)
  assert (
    main(['import', 'crates', 'demo', '--index-url', index.as_uri(), '--json']) == 0
  )
  data = json.loads(capsys.readouterr().out)
  assert data['package'] == 'rust-demo'
  assert data['version'] == '1.2.0'
  assert data['crate'] == 'demo'
  assert data['sha256_hex'] == 'bb' * 32

  assert (
    main(
      [
        'import',
        'crates',
        'demo',
        '--index-url',
        index.as_uri(),
        '--version',
        '1.1.0',
      ]
    )
    == 0
  )
  output = capsys.readouterr().out
  assert 'rust_demo = package(' in output
  assert "version='1.1.0'" in output


def test_cli_reports_a_missing_index(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  assert (
    main(['import', 'crates', 'demo', '--index-url', (tmp_path / 'missing').as_uri()])
    == 1
  )
  assert capsys.readouterr().err.startswith('sods:')
