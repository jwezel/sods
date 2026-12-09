'''Substitute-layer errors.'''

from __future__ import annotations

from sods.core.errors import SodsError


class SubstituteError(SodsError):
  '''A binary substitute could not be fetched or verified.'''


class NarInfoError(SubstituteError, ValueError):
  '''A narinfo document is malformed.'''


class SignatureError(SubstituteError):
  '''A narinfo signature is missing or invalid.'''
