'''SODS: a Guix-shaped, Python-implemented derivation system.'''

from sods.core.errors import (
  Base32Error,
  CanonicalError,
  ContextLostError,
  CycleError,
  InvalidStorePath,
  SodsError,
)
from sods.core.hashing import Hash, HashAlgorithm, sha256
from sods.core.lazy import Lazy
from sods.core.storepath import (
  DEFAULT_STORE_DIR,
  StorePath,
  fixed_output_path,
  make_store_path,
  output_path,
  source_path,
  text_path,
)
from sods.core.text import Text
from sods.core.values import Map, record

__version__ = '0.2.0'

__all__ = [
  'Base32Error',
  'CanonicalError',
  'ContextLostError',
  'CycleError',
  'DEFAULT_STORE_DIR',
  'Hash',
  'HashAlgorithm',
  'InvalidStorePath',
  'Lazy',
  'Map',
  'SodsError',
  'StorePath',
  'Text',
  '__version__',
  'fixed_output_path',
  'make_store_path',
  'output_path',
  'record',
  'sha256',
  'source_path',
  'text_path',
]
