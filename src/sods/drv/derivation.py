'''The Derivation value.

A derivation is a pure description of a build.  It names its inputs, its
builder, its environment, and how its outputs are addressed; it does not build
anything.  Output paths and the derivation hash are computed by
``DerivationGraph``, which also checks that the graph is acyclic and that every
store path mentioned by a ``Text`` is actually an input.
'''

from __future__ import annotations

from sods.core.storepath import StorePath, valid_name
from sods.core.text import Text
from sods.core.values import Map, record
from sods.drv.errors import InvalidDerivation
from sods.drv.output import Output, OutputKind


@record
class Derivation:
  '''A build description with value semantics.'''

  name: str
  system: str
  builder: Text
  args: tuple[Text, ...] = ()
  env: Map[str, Text] = Map()
  outputs: tuple[Output, ...] = (Output('out'),)
  input_drvs: Map[StorePath, frozenset[str]] = Map()
  input_srcs: frozenset[StorePath] = frozenset()
  allowed_references: frozenset[StorePath] | None = None
  substitutable: bool = True
  timeout: int | None = None
  cores: int | None = None
  local_build: bool = False
  sandbox: bool = True
  impure_host_toolchain: bool = False

  def __post_init__(self) -> None:
    if not valid_name(self.name):
      raise InvalidDerivation(f'invalid derivation name: {self.name!r}')
    if not self.system:
      raise InvalidDerivation('a derivation needs a system')
    if not self.outputs:
      raise InvalidDerivation('a derivation needs at least one output')
    output_names = [output.name for output in self.outputs]
    if len(set(output_names)) != len(output_names):
      raise InvalidDerivation('duplicate output names')
    fixed = [output for output in self.outputs if output.kind is OutputKind.FIXED]
    if fixed and (len(self.outputs) != 1 or fixed[0].name != 'out'):
      raise InvalidDerivation(
        "fixed-output derivations have exactly one output named 'out'"
      )
    object.__setattr__(
      self,
      'outputs',
      tuple(sorted(self.outputs, key=lambda output: output.name)),
    )
    if set(self.input_drvs.keys()) & self.input_srcs:
      raise InvalidDerivation('a path cannot be both an input drv and a source')
    for output_names_requested in self.input_drvs.values():
      if not output_names_requested:
        raise InvalidDerivation('an input derivation needs at least one output')
    for key in self.env.keys():
      if not key or '=' in key or '\0' in key:
        raise InvalidDerivation(f'invalid environment variable name: {key!r}')
    if self.timeout is not None and self.timeout < 0:
      raise InvalidDerivation('timeout must not be negative')
    if self.cores is not None and self.cores < 1:
      raise InvalidDerivation('cores must be positive')

  @property
  def output_names(self) -> tuple[str, ...]:
    '''Return the output names in declaration order.'''
    return tuple(output.name for output in self.outputs)

  def output(self, name: str) -> Output:
    '''Return the output called ``name``.'''
    for output in self.outputs:
      if output.name == name:
        return output
    raise KeyError(name)

  @property
  def is_fixed_output(self) -> bool:
    '''Return whether this is a fixed-output derivation.'''
    return len(self.outputs) == 1 and self.outputs[0].kind is OutputKind.FIXED

  def texts(self) -> tuple[Text, ...]:
    '''Return every Text value that can mention a store path.'''
    return (self.builder, *self.args, *self.env.values())

  def references(self) -> frozenset[StorePath]:
    '''Return every store path mentioned by this derivation's Text values.'''
    found: set[StorePath] = set()
    for text in self.texts():
      found.update(text.context)
    return frozenset(found)
