'''Profile-layer errors.'''

from __future__ import annotations

from sods.core.errors import SodsError


class ProfileError(SodsError):
  '''A profile or manifest operation failed.'''
