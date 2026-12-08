'''Derivation outputs and their addressing modes.'''

from __future__ import annotations

from enum import StrEnum

from sods.core.hashing import Hash
from sods.core.storepath import valid_name
from sods.core.values import record
from sods.drv.errors import InvalidOutput


class OutputKind(StrEnum):
  '''How an output path is determined.'''

  INPUT_ADDRESSED = 'input-addressed'
  FIXED = 'fixed'
  CONTENT_ADDRESSED = 'content-addressed'


@record
class Output:
  '''A named derivation output.

  Input-addressed outputs get their path from the derivation hash.  Fixed
  outputs get it from their declared content hash and may not be combined
  with other outputs.  Content-addressed outputs are reserved for a later
  milestone.
  '''

  name: str
  kind: OutputKind = OutputKind.INPUT_ADDRESSED
  hash: Hash | None = None
  recursive: bool = False

  def __post_init__(self) -> None:
    if not valid_name(self.name):
      raise InvalidOutput(f'invalid output name: {self.name!r}')
    if self.kind is OutputKind.CONTENT_ADDRESSED:
      raise InvalidOutput('content-addressed outputs are not implemented yet')
    if self.kind is OutputKind.FIXED:
      if self.hash is None:
        raise InvalidOutput('fixed outputs require a content hash')
    elif self.hash is not None:
      raise InvalidOutput('only fixed outputs carry a content hash')
    if self.recursive and self.kind is not OutputKind.FIXED:
      raise InvalidOutput('only fixed outputs can be recursive')
