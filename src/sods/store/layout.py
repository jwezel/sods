'''Default state locations for a single-user SODS installation.'''

from __future__ import annotations

import os
from pathlib import Path

from sods.config import load_config
from sods.core.storepath import DEFAULT_STORE_DIR


def default_state_dir() -> Path:
  '''Return the state directory (database, profiles, GC roots, logs).'''
  configured = os.environ.get('SODS_STATE_DIR')
  if configured:
    return Path(configured)
  config_state = load_config().state_dir
  if config_state is not None:
    return Path(config_state)
  return Path.home() / '.local' / 'var' / 'sods'


def default_db_path() -> Path:
  '''Return the default SQLite database path.'''
  return default_state_dir() / 'db' / 'db.sqlite'


def default_socket_path() -> Path:
  '''Return the single-user daemon socket path.'''
  return default_state_dir() / 'daemon-socket' / 'socket'


def default_store_dir() -> str:
  '''Return the configured store directory.

  ``SODS_STORE`` exists for development.  It is part of every hash, so a
  different value is a different store, not a relocated one.
  '''
  configured = os.environ.get('SODS_STORE')
  if configured:
    return configured
  config_store = load_config().store_dir
  if config_store is not None:
    return config_store
  return DEFAULT_STORE_DIR


def gcroots_dir() -> Path:
  '''Return the GC roots directory.'''
  return default_state_dir() / 'gcroots'


def profiles_dir() -> Path:
  '''Return the profile generations directory.'''
  return default_state_dir() / 'profiles'


def log_dir() -> Path:
  '''Return the build log directory.'''
  return default_state_dir() / 'log' / 'sods'
