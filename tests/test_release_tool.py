'''Tests for the release consistency check.'''

from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / 'tools' / 'check_release.py'


def _run(*arguments: str) -> subprocess.CompletedProcess[str]:
  return subprocess.run(
    [sys.executable, str(SCRIPT), *arguments],
    capture_output=True,
    text=True,
    check=False,
  )


def test_release_check_accepts_the_current_version() -> None:
  version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))[
    'project'
  ]['version']
  result = _run(f'v{version}', '--root', str(ROOT))
  assert result.returncode == 0, result.stderr
  assert f'release check: v{version} ok' in result.stdout


def test_release_check_rejects_a_mismatched_tag() -> None:
  result = _run('v0.0.0', '--root', str(ROOT))
  assert result.returncode == 1
  assert 'version' in result.stderr


def test_release_check_requires_a_changelog_entry(tmp_path: Path) -> None:
  (tmp_path / 'pyproject.toml').write_text(
    '[project]\nname = "demo"\nversion = "1.2.3"\n', encoding='utf-8'
  )
  init = tmp_path / 'src' / 'sods' / '__init__.py'
  init.parent.mkdir(parents=True)
  init.write_text("__version__ = '1.2.3'\n", encoding='utf-8')
  (tmp_path / 'CHANGELOG.md').write_text(
    '# Changelog\n\n## [Unreleased]\n', encoding='utf-8'
  )
  result = _run('v1.2.3', '--root', str(tmp_path))
  assert result.returncode == 1
  assert 'CHANGELOG.md' in result.stderr
