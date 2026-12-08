'''Package-layer errors.'''

from __future__ import annotations

from sods.core.errors import SodsError


class PackageError(SodsError):
  '''A package value is malformed or cannot be planned.'''


class OriginError(PackageError):
  '''A source origin is malformed or failed verification.'''


class PhaseError(PackageError):
  '''A phase operation is invalid.'''
