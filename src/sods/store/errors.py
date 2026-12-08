'''Store-layer errors.'''

from __future__ import annotations

from sods.core.errors import SodsError


class StoreError(SodsError):
  '''A store operation failed.'''


class NarError(SodsError, ValueError):
  '''A NAR archive is malformed or cannot be produced.'''


class UnknownReference(StoreError):
  '''A path references a store object that is not valid.'''


class PathCollision(StoreError):
  '''A store path exists on disk but is not registered.'''
