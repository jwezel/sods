'''Check that a release tag matches the project version and changelog.'''

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path


def check(root: Path, tag: str) -> list[str]:
  '''Return consistency issues for ``tag`` under ``root``.'''
  expected = tag[1:] if tag.startswith('v') else tag
  issues: list[str] = []

  try:
    data = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))
    project_version = data['project']['version']
  except (OSError, KeyError, TypeError, ValueError) as error:
    issues.append(f'cannot read pyproject version: {error}')
    project_version = None
  if project_version is not None and project_version != expected:
    issues.append(f'pyproject version {project_version} != tag {tag}')

  try:
    init = (root / 'src' / 'sods' / '__init__.py').read_text(encoding='utf-8')
    match = re.search(r"^__version__ = '([^']+)'$", init, re.MULTILINE)
    package_version = match.group(1) if match else None
  except OSError as error:
    issues.append(f'cannot read package version: {error}')
    package_version = None
  if package_version is None:
    issues.append('src/sods/__init__.py has no __version__')
  elif package_version != expected:
    issues.append(f'package version {package_version} != tag {tag}')

  try:
    changelog = (root / 'CHANGELOG.md').read_text(encoding='utf-8')
  except OSError as error:
    issues.append(f'cannot read CHANGELOG.md: {error}')
  else:
    pattern = rf'^## \[{re.escape(expected)}\]'
    if not re.search(pattern, changelog, re.MULTILINE):
      issues.append(f'CHANGELOG.md has no entry for {expected}')

  return issues


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('tag', metavar='TAG', help='release tag, for example v0.1.0')
  parser.add_argument('--root', type=Path, default=Path('.'))
  arguments = parser.parse_args(argv)
  issues = check(arguments.root, arguments.tag)
  if issues:
    for issue in issues:
      print(f'release check: {issue}', file=sys.stderr)
    return 1
  print(f'release check: {arguments.tag} ok')
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
