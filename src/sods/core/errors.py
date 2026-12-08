'''Exceptions shared by the SODS core.'''

from __future__ import annotations


class SodsError(Exception):
  '''Base class for all SODS errors.'''


class Base32Error(SodsError, ValueError):
  '''A string is not valid Nix base32.'''


class CanonicalError(SodsError, TypeError):
  '''A value has no canonical serialisation.'''


class ContextLostError(SodsError, TypeError):
  '''A store-path context would be silently dropped.'''


class CycleError(SodsError, RuntimeError):
  '''A lazy value depends on itself.'''


class InvalidStorePath(SodsError, ValueError):
  '''A store path, or one of its components, is malformed.'''
