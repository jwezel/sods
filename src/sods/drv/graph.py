'''Derivation hashing, output paths, and graph validation.'''

from __future__ import annotations

from sods.core.hashing import Hash, sha256
from sods.core.storepath import (
  DEFAULT_STORE_DIR,
  StorePath,
  fixed_output_path,
  output_path,
  output_path_name,
  text_path,
)
from sods.core.values import Map
from sods.drv.canonical import drv_bytes, hash_bytes
from sods.drv.derivation import Derivation
from sods.drv.errors import (
  ContextError,
  DerivationCycle,
  DerivationError,
  InvalidDerivation,
  UnknownDerivation,
)
from sods.drv.output import Output
from sods.store.store import Store


class DerivationGraph:
  '''A collection of derivations with their computed hashes and paths.

  The graph is the pure analogue of Nix's store-backed hash modulo: a
  derivation's hash is computed from its inputs' hashes, not from their
  ``.drv`` store paths.  That removes the ``.drv`` path from the hash, but it
  does not make the hash relocatable: store paths in the builder, arguments,
  environment, input sources, and fixed outputs are still part of the input,
  exactly as in Nix.
  '''

  def __init__(self, store_dir: str = DEFAULT_STORE_DIR) -> None:
    self.store_dir = store_dir
    self._by_path: dict[StorePath, Derivation] = {}
    self._hashes: dict[Derivation, Hash] = {}
    self._output_paths: dict[Derivation, Map[str, StorePath]] = {}
    self._drv_paths: dict[Derivation, StorePath] = {}
    self._visiting: set[Derivation] = set()

  def add(self, derivation: Derivation) -> StorePath:
    '''Register ``derivation`` and return its ``.drv`` store path.'''
    for input_path in derivation.input_drvs:
      if input_path not in self._by_path:
        raise UnknownDerivation(f'input derivation is not registered: {input_path}')
    for input_path, requested in derivation.input_drvs.items():
      input_derivation = self._by_path[input_path]
      for name in requested:
        try:
          input_derivation.output(name)
        except KeyError as error:
          raise InvalidDerivation(
            f'input derivation {input_path} has no output {name!r}'
          ) from error

    own_paths = self.output_paths(derivation)
    allowed = self._input_paths(derivation)
    self._check_allowed_references(derivation, allowed)
    self._check_context(derivation, own_paths, allowed)
    drv_path = self.drv_path(derivation)
    existing = self._by_path.get(drv_path)
    if existing is not None and existing != derivation:
      raise DerivationError(f'two derivations map to the same .drv path: {drv_path}')
    self._by_path[drv_path] = derivation
    return drv_path

  def get(self, drv_path: StorePath) -> Derivation | None:
    '''Return the derivation registered at ``drv_path``.'''
    return self._by_path.get(drv_path)

  @property
  def derivations(self) -> tuple[Derivation, ...]:
    '''Return the registered derivations.'''
    return tuple(self._by_path.values())

  def hash(self, derivation: Derivation) -> Hash:
    '''Return the derivation hash, with input drv paths replaced by hashes.'''
    cached = self._hashes.get(derivation)
    if cached is not None:
      return cached
    if derivation in self._visiting:
      raise DerivationCycle('input derivations form a cycle')
    self._visiting.add(derivation)
    try:
      if derivation.is_fixed_output:
        output = derivation.outputs[0]
        output_paths = {output.name: str(self._fixed_output_path(derivation, output))}
        input_keys = {path: str(path) for path in derivation.input_drvs}
      else:
        input_keys: dict[StorePath, str] = {}
        for input_path in derivation.input_drvs:
          input_derivation = self._by_path.get(input_path)
          if input_derivation is None:
            raise UnknownDerivation(f'input derivation is not registered: {input_path}')
          input_keys[input_path] = str(self.hash(input_derivation))
        output_paths = {output.name: '' for output in derivation.outputs}
      result = sha256(hash_bytes(derivation, output_paths, input_keys))
      self._hashes[derivation] = result
      return result
    finally:
      self._visiting.discard(derivation)

  def output_paths(self, derivation: Derivation) -> Map[str, StorePath]:
    '''Return the computed path of every output.'''
    cached = self._output_paths.get(derivation)
    if cached is not None:
      return cached
    if derivation.is_fixed_output:
      output = derivation.outputs[0]
      result = Map([(output.name, self._fixed_output_path(derivation, output))])
    else:
      derivation_hash = self.hash(derivation)
      result = Map(
        (
          output.name,
          output_path(
            output.name,
            derivation_hash,
            derivation.name,
            store_dir=self.store_dir,
          ),
        )
        for output in derivation.outputs
      )
    self._output_paths[derivation] = result
    return result

  def drv_path(self, derivation: Derivation) -> StorePath:
    '''Return the store path of the ``.drv`` text file.'''
    cached = self._drv_paths.get(derivation)
    if cached is not None:
      return cached
    paths = self.output_paths(derivation)
    payload = drv_bytes(derivation, {name: str(path) for name, path in paths.items()})
    references = self._drv_references(derivation)
    result = text_path(
      f'{derivation.name}.drv',
      sha256(payload),
      references,
      store_dir=self.store_dir,
    )
    self._drv_paths[derivation] = result
    return result

  def write_drv(self, store: Store, derivation: Derivation) -> StorePath:
    '''Write the ``.drv`` file through a store and return its path.'''
    if store.store_dir != self.store_dir:
      raise DerivationError(
        f'store directory {store.store_dir!r} does not match graph '
        f'directory {self.store_dir!r}'
      )
    paths = self.output_paths(derivation)
    payload = drv_bytes(derivation, {name: str(path) for name, path in paths.items()})
    references = self._drv_references(derivation)
    expected = self.drv_path(derivation)
    actual = store.add_text_to_store(
      f'{derivation.name}.drv', payload, references=references
    )
    if actual != expected:
      raise DerivationError(f'store wrote {actual} but the graph computed {expected}')
    return actual

  def _fixed_output_path(self, derivation: Derivation, output: Output) -> StorePath:
    if output.hash is None:
      raise InvalidDerivation('fixed output has no content hash')
    return fixed_output_path(
      output_path_name(derivation.name, output.name),
      output.hash,
      recursive=output.recursive,
      store_dir=self.store_dir,
    )

  def _check_context(
    self,
    derivation: Derivation,
    own_paths: Map[str, StorePath],
    allowed: set[StorePath],
  ) -> None:
    own = set(own_paths.values())
    for text in derivation.texts():
      for reference in text.context:
        if reference in own:
          raise ContextError(
            f'derivation {derivation.name} mentions its own output '
            f'{reference}; self-references are not supported yet'
          )
        if reference not in allowed:
          raise ContextError(
            f'derivation {derivation.name} mentions {reference}, '
            'which is not an input'
          )

  def _input_paths(self, derivation: Derivation) -> set[StorePath]:
    allowed: set[StorePath] = set(derivation.input_srcs)
    for input_path, requested in derivation.input_drvs.items():
      input_paths = self.output_paths(self._by_path[input_path])
      for name in requested:
        allowed.add(input_paths[name])
    return allowed

  def _check_allowed_references(
    self, derivation: Derivation, allowed: set[StorePath]
  ) -> None:
    if derivation.allowed_references is None:
      return
    invalid = derivation.allowed_references - allowed
    if invalid:
      names = ', '.join(sorted(str(reference) for reference in invalid))
      raise InvalidDerivation(
        f'derivation {derivation.name} allows references that are not inputs: '
        f'{names}'
      )

  def _drv_references(self, derivation: Derivation) -> frozenset[StorePath]:
    references = frozenset(derivation.input_drvs) | derivation.input_srcs
    if derivation.allowed_references:
      references |= derivation.allowed_references
    return references
