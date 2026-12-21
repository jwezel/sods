'''``sods init``: create the store, state directories, and database.'''

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sods.config import Config, config_path, load_config, write_config
from sods.store import layout
from sods.store.store import LocalStore


def add_init_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``init`` command.'''
  init = subparsers.add_parser('init', help='initialize a store and state directory')
  init.add_argument(
    '--store-dir',
    default=None,
    help='store directory (default: configured value or /sods/store)',
  )
  init.add_argument(
    '--db',
    default=None,
    help='store database (default: <state-dir>/db/db.sqlite)',
  )
  init.add_argument(
    '--state-dir',
    default=None,
    help='state directory (default: configured value or ~/.local/var/sods)',
  )
  init.add_argument(
    '--rootless',
    action='store_true',
    help='use per-user store and state paths and save them in the config file',
  )
  init.add_argument(
    '--write-config',
    action='store_true',
    help='save the resolved store and state paths in the config file',
  )
  init.add_argument(
    '--config',
    type=Path,
    default=None,
    help='configuration file (default: $SODS_CONFIG or ~/.config/sods/config.toml)',
  )


def _rootless_paths() -> tuple[Path, Path]:
  data_home = os.environ.get('XDG_DATA_HOME')
  if data_home:
    data_root = Path(data_home)
  else:
    data_root = Path.home() / '.local' / 'share'
  return (
    data_root / 'sods' / 'store',
    Path.home() / '.local' / 'var' / 'sods',
  )


def run_init_command(arguments: argparse.Namespace) -> int:
  '''Create the directories and database, optionally saving configuration.'''
  try:
    target_config = arguments.config if arguments.config is not None else config_path()
    if arguments.rootless:
      default_store, default_state = _rootless_paths()
      store_dir = (
        Path(arguments.store_dir) if arguments.store_dir is not None else default_store
      )
      state_dir = (
        Path(arguments.state_dir) if arguments.state_dir is not None else default_state
      )
    else:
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
    db_path = (
      Path(arguments.db) if arguments.db is not None else state_dir / 'db' / 'db.sqlite'
    )
    store_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / 'log').mkdir(parents=True, exist_ok=True)
    (state_dir / 'profiles').mkdir(parents=True, exist_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with LocalStore(str(store_dir), db_path):
      pass
    write = arguments.write_config or arguments.rootless
    if write:
      existing = load_config(target_config) if target_config.is_file() else Config()
      write_config(
        Config(
          store_dir=str(store_dir),
          state_dir=str(state_dir),
          substitute_urls=existing.substitute_urls,
          public_keys=existing.public_keys,
        ),
        target_config,
      )
  except (OSError, ValueError) as error:
    print(f'sods: cannot initialize: {error}', file=sys.stderr)
    print(
      'sods: use --rootless for per-user directories or run with the required permissions',
      file=sys.stderr,
    )
    return 1
  print(f'store: {store_dir}')
  print(f'state: {state_dir}')
  print(f'db: {db_path}')
  if write:
    print(f'config: {target_config}')
  return 0
