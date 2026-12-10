'''The pinned Guix bootstrap seed.

The seed is a set of fixed-output tarballs from Guix's ``%bootstrap-*``
sources.  It replaces the former hex0…hex52 self-hosted ladder.
'''

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.guix import (
  GUIX_BOOTSTRAP_MIRRORS,
  GUIX_BOOTSTRAP_SOURCES,
  GUIX_COMMIT,
  SYSTEM,
  BootstrapSource,
  bootstrap_source,
  bootstrap_sources,
)
from sods.bootstrap.manifest import (
  BootstrapSeed,
  SeedEntry,
  load_seed,
  verify_seed,
  write_seed,
)

__all__ = [
  'BootstrapError',
  'BootstrapSeed',
  'BootstrapSource',
  'GUIX_BOOTSTRAP_MIRRORS',
  'GUIX_BOOTSTRAP_SOURCES',
  'GUIX_COMMIT',
  'SYSTEM',
  'SeedEntry',
  'bootstrap_source',
  'bootstrap_sources',
  'load_seed',
  'verify_seed',
  'write_seed',
]
