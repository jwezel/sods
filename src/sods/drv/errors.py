'''Derivation-layer errors.'''

from __future__ import annotations

from sods.core.errors import SodsError


class DerivationError(SodsError):
  '''A derivation operation failed.'''


class InvalidDerivation(DerivationError, ValueError):
  '''A derivation value violates a structural invariant.'''


class InvalidOutput(DerivationError, ValueError):
  '''An output description is malformed.'''


class UnknownDerivation(DerivationError):
  '''A referenced input derivation is not in the graph.'''


class DerivationCycle(DerivationError):
  '''Input derivations form a cycle.'''


class ContextError(DerivationError):
  '''A text mentions a store path that is not an input, or itself.'''


class DerivationFormatError(DerivationError, ValueError):
  '''A serialised derivation cannot be parsed.'''
