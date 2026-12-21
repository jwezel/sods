'''``sods doctor``: check the local installation prerequisites.'''

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from sods.config import config_path, load_config
from sods.store import layout


def add_doctor_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``doctor`` command.'''
  doctor = subparsers.add_parser(
    'doctor', help='check platform, sandbox, and store prerequisites'
  )
  doctor.add_argument('--store-dir', default=None)
  doctor.add_argument('--state-dir', default=None)


def _check_python() -> tuple[str, bool, str]:
  version = sys.version.split()[0]
  ok = sys.version_info >= (3, 12)
  return (
    'python',
    ok,
    f'ok ({version})' if ok else f'fail (needs 3.12+, got {version})',
  )


def _check_bwrap() -> tuple[str, bool, str]:
  executable = shutil.which('bwrap')
  if executable is None:
    return ('bwrap', False, 'missing')
  try:
    completed = subprocess.run(
      [executable, '--unshare-all', '--die-with-parent', '--bind', '/', '/', 'true'],
      capture_output=True,
      check=False,
      timeout=10,
    )
  except (OSError, subprocess.SubprocessError) as error:
    return ('bwrap', False, f'fail ({error})')
  if completed.returncode != 0:
    detail = completed.stderr.decode('utf-8', 'replace').strip()
    return ('bwrap', False, f'fail ({detail or completed.returncode})')
  return ('bwrap', True, f'ok ({executable})')


def _check_directory(name: str, path: Path) -> tuple[str, bool, str]:
  if not path.exists():
    return (f'{name} {path}', False, 'missing (run `sods init`)')
  if not path.is_dir():
    return (f'{name} {path}', False, 'not a directory')
  if not os.access(path, os.R_OK | os.W_OK | os.X_OK):
    return (f'{name} {path}', False, 'not writable')
  return (f'{name} {path}', True, 'ok')


def _check_database(path: Path) -> tuple[str, bool, str]:
  if not path.is_file():
    return (f'db {path}', False, 'missing (run `sods init`)')
  if not os.access(path, os.R_OK | os.W_OK):
    return (f'db {path}', False, 'not writable')
  return (f'db {path}', True, 'ok')


def _check_config() -> tuple[str, bool, str]:
  path = config_path()
  if not path.is_file():
    return ('config', True, 'ok (defaults)')
  try:
    load_config(path)
  except ValueError as error:
    return ('config', False, f'fail ({error})')
  return ('config', True, f'ok ({path})')


def run_doctor_command(arguments: argparse.Namespace) -> int:
  '''Print installation checks and return non-zero if any fail.'''
  store_dir = (
    Path(arguments.store_dir)
    if arguments.store_dir is not None
    else Path(layout.default_store_dir())
  )
  state_dir = (
    Path(arguments.state_dir)
    if arguments.state_dir is not None
    else layout.default_state_dir()
  )
  checks = [
    _check_python(),
    _check_bwrap(),
    _check_directory('store', store_dir),
    _check_directory('state', state_dir),
    _check_database(state_dir / 'db' / 'db.sqlite'),
    _check_config(),
  ]
  all_ok = True
  for name, ok, detail in checks:
    print(f'{name}: {detail}')
    if not ok:
      all_ok = False
  return 0 if all_ok else 1
