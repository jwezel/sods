'''Read Nix/Guix ``Derive(...)`` derivations and reproduce their hashes.

SODS's own canonical syntax is not Nix's ATerm syntax, so a SODS derivation
hash cannot match Guix's.  This module implements the algorithm Guix uses
(``derivation-hash`` in ``guix/derivations.scm`` and
``hashDerivationModulo`` in ``nix/libstore/derivations.cc``) over the real
ATerm form, which is the store-layout half of C4:

* a fixed-output derivation hashes ``fixed:out:[r:]<algo>:<hash>:<path>``;
* a regular derivation hashes its ATerm serialisation with its own output
  paths and output-valued environment entries emptied, and with input
  derivation paths replaced by their hashes;
* an output path is ``output:<name>`` hashed into a ``makeStorePath``.

Emitting a derivation that *matches* Guix still requires the same builder
script, environment, and input closure.  This module only proves that, given
the closure, the paths agree.
'''

from __future__ import annotations

from collections.abc import Callable, Mapping

from sods.core.hashing import Hash, sha256
from sods.core.storepath import StorePath, fixed_output_path, output_path
from sods.core.values import Map, record
from sods.drv.errors import DerivationFormatError


@record
class GuixOutput:
  '''One output of a Nix/Guix derivation.'''

  name: str
  path: str
  algorithm: str
  hash_hex: str
  recursive: bool

  @property
  def is_fixed(self) -> bool:
    '''Return whether this output carries a content hash.'''
    return bool(self.hash_hex)


@record
class GuixDerivation:
  '''A parsed ``Derive(...)`` derivation.'''

  outputs: Map[str, GuixOutput]
  inputs: Map[str, frozenset[str]]
  sources: tuple[str, ...]
  system: str
  builder: str
  args: tuple[str, ...]
  env: Map[str, str]

  @property
  def fixed_output(self) -> GuixOutput | None:
    '''Return the single fixed output, if this is a fixed-output derivation.'''
    if len(self.outputs) != 1:
      return None
    output = self.outputs.get('out')
    return output if output is not None and output.is_fixed else None

  @property
  def name(self) -> str:
    '''Return the package name recorded in an output path.'''
    output = self.outputs.get('out') or next(
      iter(sorted(self.outputs.values(), key=lambda item: item.name))
    )
    basename = output.path.rsplit('/', 1)[-1]
    if '-' not in basename:
      raise DerivationFormatError(f'output path has no store hash: {output.path!r}')
    name = basename.split('-', 1)[1]
    suffix = f'-{output.name}'
    if output.name != 'out' and name.endswith(suffix):
      name = name[: -len(suffix)]
    return name

  @property
  def store_dir(self) -> str:
    '''Return the store directory used by the declared output paths.'''
    for output in self.outputs.values():
      if output.path.startswith('/'):
        return output.path.rsplit('/', 1)[0]
    return '/gnu/store'


class GuixHasher:
  '''Compute Nix/Guix derivation hashes, loading inputs on demand.'''

  def __init__(self, load: Callable[[str], GuixDerivation] | None = None) -> None:
    self._load = load or _load_from_file
    self._by_path: dict[str, Hash] = {}
    self._by_derivation: dict[GuixDerivation, Hash] = {}

  def _input_hash(self, derivation: GuixDerivation, path: str) -> Hash:
    '''Return the hash Guix substitutes for the input at ``path``.'''
    cached = self._by_path.get(path)
    if cached is not None:
      return cached
    if path not in derivation.inputs:
      raise DerivationFormatError(f'input is not declared: {path}')
    result = self.full_hash(self._load(path))
    self._by_path[path] = result
    return result

  def full_hash(self, derivation: GuixDerivation) -> Hash:
    '''Hash a derivation as an input, keeping its real output paths.'''
    cached = self._by_derivation.get(derivation)
    if cached is not None:
      return cached
    fixed = derivation.fixed_output
    if fixed is not None:
      prefix = 'r:' if fixed.recursive else ''
      tag = f'fixed:out:{prefix}{fixed.algorithm}:{fixed.hash_hex}:{fixed.path}'
      result = sha256(tag.encode())
    else:
      inputs = self._masked_inputs(derivation)
      result = sha256(unparse_derivation(derivation, inputs, mask_outputs=False))
    self._by_derivation[derivation] = result
    return result

  def masked_hash(self, derivation: GuixDerivation) -> Hash:
    '''Hash a derivation with its own output paths masked.'''
    inputs = self._masked_inputs(derivation)
    return sha256(unparse_derivation(derivation, inputs, mask_outputs=True))

  def output_paths(
    self, derivation: GuixDerivation, store_dir: str | None = None
  ) -> Map[str, StorePath]:
    '''Compute the output paths Guix assigns to ``derivation``.'''
    directory = store_dir or derivation.store_dir
    fixed = derivation.fixed_output
    if fixed is not None:
      return Map(
        [
          (
            fixed.name,
            fixed_output_path(
              derivation.name,
              Hash.from_hex(fixed.hash_hex),
              recursive=fixed.recursive,
              store_dir=directory,
            ),
          )
        ]
      )
    drv_hash = self.masked_hash(derivation)
    return Map(
      (
        name,
        output_path(name, drv_hash, derivation.name, store_dir=directory),
      )
      for name in sorted(derivation.outputs)
    )

  def _masked_inputs(self, derivation: GuixDerivation) -> dict[str, list[str]]:
    masked: dict[str, list[str]] = {}
    for path, outputs in derivation.inputs.items():
      key = self._input_hash(derivation, path).hexdigest
      masked[key] = sorted(outputs)
    return masked


@record
class GuixVerification:
  '''The declared and computed path of one output.'''

  name: str
  declared: str
  computed: str

  @property
  def matches(self) -> bool:
    '''Return whether the computed path agrees with the declared one.'''
    return self.declared == self.computed


def verify(
  derivation: GuixDerivation, hasher: GuixHasher | None = None
) -> tuple[GuixVerification, ...]:
  '''Compare every declared output path with the computed one.'''
  engine = hasher or GuixHasher()
  computed = engine.output_paths(derivation)
  return tuple(
    GuixVerification(
      name,
      output.path,
      computed[name].path,
    )
    for name, output in sorted(derivation.outputs.items())
  )


def serialize_derivation(derivation: GuixDerivation) -> bytes:
  '''Serialise a derivation in Nix's ATerm syntax, including real paths.'''
  inputs = {path: sorted(names) for path, names in derivation.inputs.items()}
  return unparse_derivation(derivation, inputs, mask_outputs=False)


def unparse_derivation(
  derivation: GuixDerivation,
  inputs: Mapping[str, list[str]],
  *,
  mask_outputs: bool,
) -> bytes:
  '''Serialise a derivation in Nix's ATerm syntax for hashing.'''
  parts = ['Derive([']
  outputs = []
  for name in sorted(derivation.outputs):
    output = derivation.outputs[name]
    path = '' if mask_outputs else output.path
    outputs.append(
      '('
      + ','.join(
        (
          quote(name),
          quote(path),
          quote(output.algorithm),
          quote(output.hash_hex),
        )
      )
      + ')'
    )
  parts.append(','.join(outputs))
  parts.append('],[')
  parts.append(
    ','.join(
      '(' + quote(key) + ',' + quote_list(sorted(inputs[key])) + ')'
      for key in sorted(inputs)
    )
  )
  parts.append('],')
  parts.append(quote_list(sorted(derivation.sources)))
  parts.append(',')
  parts.append(quote(derivation.system))
  parts.append(',')
  parts.append(quote(derivation.builder))
  parts.append(',')
  parts.append(quote_list(list(derivation.args)))
  parts.append(',[')
  env = []
  for key in sorted(derivation.env):
    value = derivation.env[key]
    if mask_outputs and key in derivation.outputs:
      value = ''
    env.append('(' + quote(key) + ',' + quote(value) + ')')
  parts.append(','.join(env))
  parts.append('])')
  return ''.join(parts).encode('utf-8')


def parse_derivation(data: bytes) -> GuixDerivation:
  '''Parse a ``Derive(...)`` ATerm derivation.'''
  try:
    text = data.decode('utf-8')
  except UnicodeDecodeError as error:
    raise DerivationFormatError(f'invalid derivation encoding: {error}') from error
  reader = _Reader(text)
  reader.token('Derive(')
  outputs = reader.outputs()
  reader.expect(',')
  inputs = reader.inputs()
  reader.expect(',')
  sources = reader.strings()
  reader.expect(',')
  system = reader.string()
  reader.expect(',')
  builder = reader.string()
  reader.expect(',')
  args = reader.strings()
  reader.expect(',')
  env = reader.env()
  reader.expect(')')
  if reader.position != len(text):
    reader.fail('trailing data after derivation')
  return GuixDerivation(
    Map(outputs),
    Map((path, frozenset(names)) for path, names in inputs),
    tuple(sources),
    system,
    builder,
    tuple(args),
    Map(env),
  )


def quote(value: str) -> str:
  '''Quote a string the way Nix's ``printString`` does.'''
  parts = ['"']
  for character in value:
    if character in '"\\':
      parts.append('\\' + character)
    elif character == '\n':
      parts.append('\\n')
    elif character == '\r':
      parts.append('\\r')
    elif character == '\t':
      parts.append('\\t')
    else:
      parts.append(character)
  parts.append('"')
  return ''.join(parts)


def quote_list(values: list[str]) -> str:
  '''Quote a list of strings.'''
  return '[' + ','.join(quote(value) for value in values) + ']'


def _load_from_file(path: str) -> GuixDerivation:
  from pathlib import Path

  return parse_derivation(Path(path).read_bytes())


class _Reader:
  '''A small reader for the ATerm subset used by derivations.'''

  def __init__(self, text: str) -> None:
    self.text = text
    self.position = 0

  def fail(self, message: str) -> None:
    raise DerivationFormatError(
      f'{message} at offset {self.position}: '
      f'{self.text[self.position : self.position + 20]!r}'
    )

  def expect(self, character: str) -> None:
    if self.position >= len(self.text) or self.text[self.position] != character:
      self.fail(f'expected {character!r}')
    self.position += 1

  def token(self, word: str) -> None:
    if not self.text.startswith(word, self.position):
      self.fail(f'expected {word!r}')
    self.position += len(word)

  def string(self) -> str:
    self.expect('"')
    characters: list[str] = []
    while self.position < len(self.text):
      character = self.text[self.position]
      self.position += 1
      if character == '"':
        return ''.join(characters)
      if character != '\\':
        characters.append(character)
        continue
      if self.position >= len(self.text):
        self.fail('unterminated escape')
      escape = self.text[self.position]
      self.position += 1
      if escape == 'n':
        characters.append('\n')
      elif escape == 'r':
        characters.append('\r')
      elif escape == 't':
        characters.append('\t')
      elif escape in '\\"':
        characters.append(escape)
      else:
        self.fail(f'unknown escape: \\{escape}')
    self.fail('unterminated string')
    raise AssertionError('unreachable')

  def strings(self) -> list[str]:
    self.expect('[')
    values: list[str] = []
    if self.position < len(self.text) and self.text[self.position] == ']':
      self.position += 1
      return values
    while True:
      values.append(self.string())
      if self.position < len(self.text) and self.text[self.position] == ']':
        self.position += 1
        return values
      self.expect(',')

  def outputs(self) -> list[tuple[str, GuixOutput]]:
    self.expect('[')
    values: list[tuple[str, GuixOutput]] = []
    if self.position < len(self.text) and self.text[self.position] == ']':
      self.position += 1
      return values
    while True:
      self.expect('(')
      name = self.string()
      self.expect(',')
      path = self.string()
      self.expect(',')
      algorithm = self.string()
      self.expect(',')
      hash_hex = self.string()
      self.expect(')')
      recursive = algorithm.startswith('r:')
      values.append(
        (
          name,
          GuixOutput(
            name,
            path,
            algorithm.removeprefix('r:'),
            hash_hex,
            recursive,
          ),
        )
      )
      if self.position < len(self.text) and self.text[self.position] == ']':
        self.position += 1
        return values
      self.expect(',')

  def inputs(self) -> list[tuple[str, list[str]]]:
    self.expect('[')
    values: list[tuple[str, list[str]]] = []
    if self.position < len(self.text) and self.text[self.position] == ']':
      self.position += 1
      return values
    while True:
      self.expect('(')
      path = self.string()
      self.expect(',')
      outputs = self.strings()
      self.expect(')')
      values.append((path, outputs))
      if self.position < len(self.text) and self.text[self.position] == ']':
        self.position += 1
        return values
      self.expect(',')

  def env(self) -> list[tuple[str, str]]:
    self.expect('[')
    values: list[tuple[str, str]] = []
    if self.position < len(self.text) and self.text[self.position] == ']':
      self.position += 1
      return values
    while True:
      self.expect('(')
      key = self.string()
      self.expect(',')
      value = self.string()
      self.expect(')')
      values.append((key, value))
      if self.position < len(self.text) and self.text[self.position] == ']':
        self.position += 1
        return values
      self.expect(',')
