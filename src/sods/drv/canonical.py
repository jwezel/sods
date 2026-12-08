'''Canonical derivation serialisation and parsing.

The full form is what a ``.drv`` file stores.  The hash form is what the
derivation hash is computed over: output paths of input-addressed outputs are
masked, and input derivations are identified by their own hash instead of by
their ``.drv`` store path.  That is the Nix "hash modulo" idea, expressed in
SODS's own canonical s-expression.
'''

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from sods.core.canon import write_canonical
from sods.core.hashing import Hash
from sods.core.storepath import DEFAULT_STORE_DIR, StorePath
from sods.core.text import Text
from sods.core.values import Map
from sods.drv.derivation import Derivation
from sods.drv.errors import DerivationFormatError
from sods.drv.output import Output, OutputKind


def full_form(derivation: Derivation, output_paths: Mapping[str, str]) -> list[object]:
  '''Build the complete, human-inspectable s-expression form.'''
  return [
    'derivation',
    ['name', derivation.name],
    ['system', derivation.system],
    ['builder', derivation.builder],
    ['args', list(derivation.args)],
    ['env', list(derivation.env.items())],
    [
      'outputs',
      [
        [
          output.name,
          output.kind.value,
          output_paths[output.name],
          output.hash.render() if output.hash is not None else '',
          output.recursive,
        ]
        for output in derivation.outputs
      ],
    ],
    [
      'input-drvs',
      [
        [str(path), sorted(output_names)]
        for path, output_names in sorted(
          derivation.input_drvs.items(), key=lambda item: str(item[0])
        )
      ],
    ],
    ['input-srcs', sorted(derivation.input_srcs, key=str)],
    [
      'allowed-references',
      (
        None
        if derivation.allowed_references is None
        else sorted(derivation.allowed_references, key=str)
      ),
    ],
    ['substitutable', derivation.substitutable],
    ['timeout', derivation.timeout],
    ['cores', derivation.cores],
    ['local-build', derivation.local_build],
    ['sandbox', derivation.sandbox],
    ['impure-host-toolchain', derivation.impure_host_toolchain],
  ]


def hash_form(
  derivation: Derivation,
  output_paths: Mapping[str, str],
  input_keys: Mapping[StorePath, str],
) -> list[object]:
  '''Build the form that is hashed to identify the derivation.'''
  input_entries = [
    (input_keys[path], tuple(sorted(output_names)))
    for path, output_names in derivation.input_drvs.items()
  ]
  input_entries.sort()
  return [
    'derivation-hash',
    ['name', derivation.name],
    ['system', derivation.system],
    ['builder', derivation.builder],
    ['args', list(derivation.args)],
    ['env', list(derivation.env.items())],
    [
      'outputs',
      [
        [
          output.name,
          output.kind.value,
          output_paths[output.name],
          output.hash.render() if output.hash is not None else '',
          output.recursive,
        ]
        for output in derivation.outputs
      ],
    ],
    [
      'input-drvs',
      [[key, list(names)] for key, names in input_entries],
    ],
    ['input-srcs', sorted(derivation.input_srcs, key=str)],
    ['impure-host-toolchain', derivation.impure_host_toolchain],
  ]


def drv_bytes(derivation: Derivation, output_paths: Mapping[str, str]) -> bytes:
  '''Serialise the complete derivation.'''
  return write_canonical(full_form(derivation, output_paths))


def hash_bytes(
  derivation: Derivation,
  output_paths: Mapping[str, str],
  input_keys: Mapping[StorePath, str],
) -> bytes:
  '''Serialise the derivation for hashing.'''
  return write_canonical(hash_form(derivation, output_paths, input_keys))


def read_drv(data: bytes, store_dir: str = DEFAULT_STORE_DIR) -> Derivation:
  '''Parse a full canonical derivation.'''
  try:
    form = parse_sexpr(data.decode('utf-8'))
  except (UnicodeDecodeError, DerivationFormatError) as error:
    raise DerivationFormatError(f'invalid derivation encoding: {error}') from error
  if not isinstance(form, list) or not form or form[0] != 'derivation':
    raise DerivationFormatError('not a derivation')

  fields: dict[str, object] = {}
  for entry in form[1:]:
    if not isinstance(entry, list) or len(entry) != 2:
      raise DerivationFormatError('malformed derivation field')
    key, value = entry
    if not isinstance(key, str):
      raise DerivationFormatError('derivation field name is not a string')
    fields[key] = value

  def field(name: str) -> object:
    if name not in fields:
      raise DerivationFormatError(f'missing derivation field: {name}')
    return fields[name]

  raw_env = _as_list(field('env'), 'env')
  env = Map(
    (_as_str(pair[0], 'env key'), Text(_as_str(pair[1], 'env value')))
    for pair in (_as_pair(item, 'env entry') for item in raw_env)
  )

  raw_outputs = _as_list(field('outputs'), 'outputs')
  outputs: list[Output] = []
  for item in raw_outputs:
    entry = _as_list(item, 'output')
    if len(entry) != 5:
      raise DerivationFormatError('output entry must have five fields')
    name = _as_str(entry[0], 'output name')
    kind_name = _as_str(entry[1], 'output kind')
    _as_str(entry[2], 'output path')
    hash_text = _as_str(entry[3], 'output hash')
    recursive = _as_bool(entry[4], 'output recursive')
    try:
      kind = OutputKind(kind_name)
    except ValueError as error:
      raise DerivationFormatError(f'unknown output kind: {kind_name}') from error
    hash_value = Hash.parse(hash_text) if hash_text else None
    outputs.append(Output(name, kind, hash_value, recursive))

  raw_input_drvs = _as_list(field('input-drvs'), 'input-drvs')
  input_drvs = Map(
    (
      StorePath.parse(_as_str(entry[0], 'input drv path'), store_dir),
      frozenset(
        _as_str(name, 'input drv output') for name in _as_list(entry[1], 'outputs')
      ),
    )
    for entry in (_as_pair(item, 'input drv entry') for item in raw_input_drvs)
  )

  raw_input_srcs = _as_list(field('input-srcs'), 'input-srcs')
  input_srcs = frozenset(
    StorePath.parse(_as_str(item, 'input source'), store_dir) for item in raw_input_srcs
  )

  allowed_raw = field('allowed-references')
  allowed_references = (
    None
    if allowed_raw is None
    else frozenset(
      StorePath.parse(_as_str(item, 'allowed reference'), store_dir)
      for item in _as_list(allowed_raw, 'allowed-references')
    )
  )

  return Derivation(
    name=_as_str(field('name'), 'name'),
    system=_as_str(field('system'), 'system'),
    builder=Text(_as_str(field('builder'), 'builder')),
    args=tuple(
      Text(_as_str(item, 'argument')) for item in _as_list(field('args'), 'args')
    ),
    env=env,
    outputs=tuple(outputs),
    input_drvs=input_drvs,
    input_srcs=input_srcs,
    allowed_references=allowed_references,
    substitutable=_as_bool(field('substitutable'), 'substitutable'),
    timeout=_as_optional_int(field('timeout'), 'timeout'),
    cores=_as_optional_int(field('cores'), 'cores'),
    local_build=_as_bool(field('local-build'), 'local-build'),
    sandbox=_as_bool(field('sandbox'), 'sandbox'),
    impure_host_toolchain=_as_bool(
      field('impure-host-toolchain'), 'impure-host-toolchain'
    ),
  )


def _as_list(value: object, what: str) -> list[object]:
  if not isinstance(value, list):
    raise DerivationFormatError(f'{what} must be a list')
  return value


def _as_pair(value: object, what: str) -> list[object]:
  entry = _as_list(value, what)
  if len(entry) != 2:
    raise DerivationFormatError(f'{what} must have two fields')
  return entry


def _as_str(value: object, what: str) -> str:
  if not isinstance(value, str):
    raise DerivationFormatError(f'{what} must be a string')
  return value


def _as_bool(value: object, what: str) -> bool:
  if not isinstance(value, bool):
    raise DerivationFormatError(f'{what} must be a boolean')
  return value


def _as_optional_int(value: object, what: str) -> int | None:
  if value is None:
    return None
  if isinstance(value, bool) or not isinstance(value, int):
    raise DerivationFormatError(f'{what} must be an integer or nil')
  return value


class _SExprReader:
  __slots__ = ('text', 'position')

  def __init__(self, text: str) -> None:
    self.text = text
    self.position = 0

  def skip_whitespace(self) -> None:
    while self.position < len(self.text) and self.text[self.position] in ' \t\r\n':
      self.position += 1

  def read(self) -> object:
    self.skip_whitespace()
    if self.position >= len(self.text):
      raise DerivationFormatError('unexpected end of s-expression')
    character = self.text[self.position]
    if character == '(':
      self.position += 1
      items: list[object] = []
      while True:
        self.skip_whitespace()
        if self.position >= len(self.text):
          raise DerivationFormatError('unterminated s-expression')
        if self.text[self.position] == ')':
          self.position += 1
          return items
        items.append(self.read())
    if character == ')':
      raise DerivationFormatError("unexpected ')'")
    if character == '"':
      return self.read_string()
    if character == '#':
      token = self.text[self.position : self.position + 2]
      if token == '#t':
        self.position += 2
        return True
      if token == '#f':
        self.position += 2
        return False
      raise DerivationFormatError(f'unknown atom: {token!r}')
    if self.text.startswith('nil', self.position):
      self.position += 3
      return None
    return self.read_integer()

  def read_string(self) -> str:
    self.position += 1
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
        raise DerivationFormatError('unterminated escape')
      escape = self.text[self.position]
      self.position += 1
      if escape == 'n':
        characters.append('\n')
      elif escape == 't':
        characters.append('\t')
      elif escape == 'r':
        characters.append('\r')
      elif escape == '\\':
        characters.append('\\')
      elif escape == '"':
        characters.append('"')
      elif escape == 'x':
        digits = self.text[self.position : self.position + 2]
        if len(digits) != 2:
          raise DerivationFormatError('truncated hex escape')
        try:
          characters.append(chr(int(digits, 16)))
        except ValueError as error:
          raise DerivationFormatError('invalid hex escape') from error
        self.position += 2
      else:
        raise DerivationFormatError(f'unknown escape: \\{escape}')
    raise DerivationFormatError('unterminated string')

  def read_integer(self) -> int:
    start = self.position
    if self.position < len(self.text) and self.text[self.position] == '-':
      self.position += 1
    digits_start = self.position
    while self.position < len(self.text) and self.text[self.position].isdigit():
      self.position += 1
    if self.position == digits_start:
      raise DerivationFormatError(
        f'unexpected token at offset {start}: {self.text[start:start + 10]!r}'
      )
    return int(self.text[start : self.position])


def parse_sexpr(text: str) -> object:
  '''Parse the small s-expression subset used by the canonical form.'''
  reader = _SExprReader(text)
  value = reader.read()
  reader.skip_whitespace()
  if reader.position != len(text):
    raise DerivationFormatError('trailing data after s-expression')
  return value
