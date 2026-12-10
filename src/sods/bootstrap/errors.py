'''Errors raised by the bootstrap seed.'''

from __future__ import annotations

from sods.core.errors import SodsError


class BootstrapError(SodsError):
  '''A seed manifest, source, or stage0 artifact is invalid.'''
