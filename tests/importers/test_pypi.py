from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import Hash
from sods.importers.pypi import (
  default_package_name,
  package_from_release,
  release_from_index,
  render_package,
)
from sods.pkgs.errors import PackageError

PAYLOAD: dict[str, object] = {
  'info': {
    'name': 'demo',
    'version': '2.0',
    'summary': 'Demo project',
    'home_page': 'https://example.test/demo',
    'license': 'MIT',
  },
  'releases': {
    '1.0': [
      {
        'packagetype': 'sdist',
        'url': 'https://files.test/demo-1.0.tar.gz',
        'filename': 'demo-1.0.tar.gz',
        'digests': {'sha256': 'aa' * 32},
        'upload_time_iso_8601': '2024-01-01T00:00:00Z',
      }
    ],
    '2.0': [
      {
        'packagetype': 'bdist_wheel',
        'url': 'https://files.test/demo-2.0-py3-none-any.whl',
        'filename': 'demo-2.0-py3-none-any.whl',
        'digests': {'sha256': 'cc' * 32},
        'upload_time_iso_8601': '2024-02-01T00:00:00Z',
      },
      {
        'packagetype': 'sdist',
        'url': 'https://files.test/demo-2.0.tar.gz',
        'filename': 'demo-2.0.tar.gz',
        'digests': {'sha256': 'bb' * 32},
        'upload_time_iso_8601': '2024-02-01T00:00:00Z',
      },
    ],
  },
}


def test_release_from_index_selects_the_latest_sdist() -> None:
  release = release_from_index(PAYLOAD)
  assert release.project == 'demo'
  assert release.version == '2.0'
  assert release.filename == 'demo-2.0.tar.gz'
  assert release.sha256 == Hash.from_hex('bb' * 32)
  assert release.summary == 'Demo project'
  assert release.home_page == 'https://example.test/demo'
  assert release.license == 'MIT'


def test_release_from_index_honours_version() -> None:
  release = release_from_index(PAYLOAD, version='1.0')
  assert release.version == '1.0'
  assert release.sha256 == Hash.from_hex('aa' * 32)


def test_release_from_index_rejects_missing_sdist() -> None:
  with pytest.raises(PackageError, match='no source distribution'):
    release_from_index(PAYLOAD, version='3.0')


def test_release_prefers_project_urls_and_license_expression() -> None:
  payload = {
    'info': {
      'name': 'demo',
      'version': '1.0',
      'summary': 's',
      'project_urls': {'GitHub': 'https://example.test/repo'},
      'license_expression': 'MIT',
    },
    'releases': {
      '1.0': [
        {
          'packagetype': 'sdist',
          'url': 'https://files.test/demo-1.0.tar.gz',
          'filename': 'demo-1.0.tar.gz',
          'digests': {'sha256': 'aa' * 32},
        }
      ]
    },
  }
  release = release_from_index(payload)
  assert release.home_page == 'https://example.test/repo'
  assert release.license == 'MIT'


def test_package_from_release() -> None:
  release = release_from_index(PAYLOAD)
  value = package_from_release(release)
  assert value.name == 'python-demo'
  assert value.version == '2.0'
  assert value.source is not None
  assert value.source.url == 'https://files.test/demo-2.0.tar.gz'
  assert value.source.sha256 == release.sha256
  assert value.impure_host_toolchain
  assert value.build_system.name == 'pyproject-build-system'
  assert value.synopsis == 'Demo project'
  assert value.home_page == 'https://example.test/demo'
  assert value.license == 'MIT'
  assert default_package_name('attrs') == 'python-attrs'
  assert default_package_name('python-attrs') == 'python-attrs'
  assert default_package_name('Zope.Interface') == 'python-zope-interface'


def test_render_package() -> None:
  text = render_package(package_from_release(release_from_index(PAYLOAD)))
  assert 'python_demo = package(' in text
  assert 'sha256=' in text
  assert 'pyproject_build_system' in text
  assert "version='2.0'" in text


def _local_index(tmp_path: Path) -> Path:
  index = tmp_path / 'index'
  target = index / 'pypi' / 'demo'
  target.mkdir(parents=True)
  (target / 'json').write_text(json.dumps(PAYLOAD), encoding='utf-8')
  return index


def test_cli_uses_a_local_index(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  index = _local_index(tmp_path)
  assert main(['import', 'pypi', 'demo', '--index-url', index.as_uri(), '--json']) == 0
  data = json.loads(capsys.readouterr().out)
  assert data['package'] == 'python-demo'
  assert data['version'] == '2.0'
  assert data['sha256_hex'] == 'bb' * 32
  assert data['url'] == 'https://files.test/demo-2.0.tar.gz'

  assert (
    main(['import', 'pypi', 'demo', '--index-url', index.as_uri(), '--version', '1.0'])
    == 0
  )
  output = capsys.readouterr().out
  assert 'demo-1.0.tar.gz' in output
  assert "version='1.0'" in output


def test_cli_reports_a_missing_index(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  assert (
    main(['import', 'pypi', 'demo', '--index-url', (tmp_path / 'missing').as_uri()])
    == 1
  )
  assert capsys.readouterr().err.startswith('sods:')
