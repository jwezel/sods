from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import sha256
from sods.importers.hackage import (
  default_package_name,
  fetch_hackage,
  package_from_release,
  render_package,
)
from sods.pkgs.errors import PackageError


def _local_index(tmp_path: Path) -> tuple[Path, bytes]:
  index = tmp_path / 'index'
  metadata = index / 'package' / 'demo'
  metadata.mkdir(parents=True)
  (metadata / 'preferred.json').write_text(
    json.dumps({'normal-version': ['1.0', '1.1']}), encoding='utf-8'
  )
  tarball = index / 'package' / 'demo-1.1' / 'demo-1.1.tar.gz'
  tarball.parent.mkdir(parents=True)
  payload = b'hackage tarball'
  tarball.write_bytes(payload)
  return index, payload


def test_fetch_hackage_hashes_the_tarball(tmp_path: Path) -> None:
  index, payload = _local_index(tmp_path)
  release = fetch_hackage('demo', index_url=index.as_uri())
  assert release.name == 'demo'
  assert release.version == '1.1'
  assert release.sha256 == sha256(payload)
  assert release.url.endswith('/package/demo-1.1/demo-1.1.tar.gz')


def test_fetch_hackage_honours_version(tmp_path: Path) -> None:
  index = tmp_path / 'index'
  metadata = index / 'package' / 'demo'
  metadata.mkdir(parents=True)
  (metadata / 'preferred.json').write_text(
    json.dumps({'normal-version': ['1.0', '1.1']}), encoding='utf-8'
  )
  tarball = index / 'package' / 'demo-1.0' / 'demo-1.0.tar.gz'
  tarball.parent.mkdir(parents=True)
  tarball.write_bytes(b'old')
  release = fetch_hackage('demo', version='1.0', index_url=index.as_uri())
  assert release.version == '1.0'
  with pytest.raises(PackageError, match='no Hackage version'):
    fetch_hackage('demo', version='9.9', index_url=index.as_uri())


def test_package_and_render(tmp_path: Path) -> None:
  index, _ = _local_index(tmp_path)
  release = fetch_hackage('demo', index_url=index.as_uri())
  value = package_from_release(release)
  assert value.name == 'ghc-demo'
  assert value.version == '1.1'
  assert value.build_system.name == 'haskell-build-system'
  assert value.impure_host_toolchain
  assert value.source is not None
  assert value.source.sha256 == release.sha256
  assert default_package_name('aeson') == 'ghc-aeson'
  text = render_package(value)
  assert 'ghc_demo = package(' in text
  assert 'haskell_build_system' in text


def test_cli_uses_a_local_index(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  index, payload = _local_index(tmp_path)
  assert (
    main(['import', 'hackage', 'demo', '--index-url', index.as_uri(), '--json']) == 0
  )
  data = json.loads(capsys.readouterr().out)
  assert data['package'] == 'ghc-demo'
  assert data['version'] == '1.1'
  assert data['hackage'] == 'demo'
  assert data['sha256_hex'] == sha256(payload).hexdigest

  assert main(['import', 'hackage', 'demo', '--index-url', index.as_uri()]) == 0
  assert 'ghc_demo = package(' in capsys.readouterr().out
