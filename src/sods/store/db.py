'''SQLite metadata for the store.

The schema mirrors the parts of the Nix schema that SODS needs now.  Store
objects are immutable; rows are inserted when a path is registered and removed
by garbage collection.
'''

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from sods.store.errors import StoreError

SCHEMA_VERSION = 1

_SCHEMA = '''
CREATE TABLE IF NOT EXISTS SchemaVersion (
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS Config (
    key TEXT NOT NULL PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ValidPaths (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    hash TEXT NOT NULL,
    nar_hash TEXT NOT NULL,
    nar_size INTEGER NOT NULL,
    deriver TEXT,
    registration_time INTEGER NOT NULL,
    ultimate INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Refs (
    referrer INTEGER NOT NULL REFERENCES ValidPaths(id) ON DELETE CASCADE,
    reference INTEGER NOT NULL REFERENCES ValidPaths(id) ON DELETE CASCADE,
    PRIMARY KEY (referrer, reference)
);

CREATE INDEX IF NOT EXISTS RefsByReference ON Refs(reference);

CREATE TABLE IF NOT EXISTS DerivationOutputs (
    drv INTEGER NOT NULL REFERENCES ValidPaths(id) ON DELETE CASCADE,
    output TEXT NOT NULL,
    path TEXT NOT NULL,
    PRIMARY KEY (drv, output)
);

CREATE TABLE IF NOT EXISTS Realisations (
    drv TEXT NOT NULL,
    output TEXT NOT NULL,
    output_path TEXT NOT NULL,
    PRIMARY KEY (drv, output)
);
'''


def open_database(path: Path, *, cross_thread: bool = False) -> sqlite3.Connection:
  '''Open (and if necessary initialise) the store database.

  ``cross_thread`` is opt-in for the daemon, whose serving thread uses a store
  opened by its caller.  Normal stores stay bound to the creating thread.
  '''
  path = Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)
  descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
  os.close(descriptor)
  connection = sqlite3.connect(path, check_same_thread=not cross_thread)
  try:
    os.chmod(path, 0o600)
  except OSError:
    pass
  connection.row_factory = sqlite3.Row
  connection.execute('PRAGMA foreign_keys = ON')
  with connection:
    connection.executescript(_SCHEMA)
    row = connection.execute('SELECT version FROM SchemaVersion LIMIT 1').fetchone()
    if row is None:
      connection.execute(
        'INSERT INTO SchemaVersion (version) VALUES (?)', (SCHEMA_VERSION,)
      )
    elif row['version'] != SCHEMA_VERSION:
      raise StoreError(f"store schema version {row['version']} is not {SCHEMA_VERSION}")
  return connection


def bind_store(connection: sqlite3.Connection, store_dir: str) -> None:
  '''Bind the database to ``store_dir``, or refuse a mismatched database.'''
  with connection:
    row = connection.execute(
      "SELECT value FROM Config WHERE key = 'store_dir'"
    ).fetchone()
    if row is None:
      connection.execute(
        "INSERT INTO Config (key, value) VALUES ('store_dir', ?)", (store_dir,)
      )
    elif row['value'] != store_dir:
      raise StoreError(f'database belongs to store {row["value"]!r}, not {store_dir!r}')
