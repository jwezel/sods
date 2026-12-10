'''Errors raised by the Guix bootstrap seed layer.'''

from __future__ import annotations

from sods.core.errors import SodsError


class BootstrapError(SodsError):
  '''A bootstrap seed or tarball is invalid.'''
