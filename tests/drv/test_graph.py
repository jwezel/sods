from __future__ import annotations

import pytest

from pathlib import Path

from sods.core.hashing import sha256
from sods.core.storepath import StorePath, fixed_output_path, output_path
from sods.core.text import Text
from sods.core.values import Map
from sods.drv.canonical import drv_bytes, hash_bytes, read_drv
from sods.drv.derivation import Derivation
from sods.drv.errors import (
  ContextError,
  InvalidDerivation,
  UnknownDerivation,
)
from sods.drv.graph import DerivationGraph
from sods.drv.output import Output, OutputKind
from sods.store.store import LocalStore

STORE = '/sods/store'
SYSTEM = 'x86_64-linux'


def fake_path(character: str, name: str) -> StorePath:
  return StorePath(character * 32, name, STORE)


def base_derivation(name: str = 'base') -> Derivation:
  return Derivation(name, SYSTEM, Text('/bin/sh'))


def test_fixed_output_path_is_content_addressed() -> None:
  content = sha256(b'payload')
  derivation = Derivation(
    'source',
    SYSTEM,
    Text('/bin/sh'),
    outputs=(Output('out', OutputKind.FIXED, content),),
  )
  graph = DerivationGraph(STORE)
  graph.add(derivation)
  path = graph.output_paths(derivation)['out']
  assert path.name == 'source'
  assert path == fixed_output_path('source', content, store_dir=STORE)

  changed = Derivation(
    'source',
    SYSTEM,
    Text('/other'),
    outputs=(Output('out', OutputKind.FIXED, content),),
  )
  graph.add(changed)
  assert graph.output_paths(changed)['out'] == path
  assert graph.hash(changed) != graph.hash(derivation)


def test_input_addressed_output_paths_use_the_derivation_hash() -> None:
  derivation = Derivation('pkg', SYSTEM, Text('/bin/sh'))
  graph = DerivationGraph(STORE)
  graph.add(derivation)
  paths = graph.output_paths(derivation)
  assert paths['out'].name == 'pkg'
  assert paths['out'] == output_path(
    'out', graph.hash(derivation), 'pkg', store_dir=STORE
  )


def test_named_outputs_get_distinct_paths() -> None:
  derivation = Derivation(
    'pkg',
    SYSTEM,
    Text('/bin/sh'),
    outputs=(Output('out'), Output('bin'), Output('doc')),
  )
  graph = DerivationGraph(STORE)
  graph.add(derivation)
  paths = graph.output_paths(derivation)
  assert paths['out'].name == 'pkg'
  assert paths['bin'].name == 'pkg-bin'
  assert paths['doc'].name == 'pkg-doc'
  assert len({str(path) for path in paths.values()}) == 3


def test_environment_changes_the_hash_and_outputs() -> None:
  first = Derivation('pkg', SYSTEM, Text('/bin/sh'), env=Map.of(VERSION=Text('1')))
  second = Derivation('pkg', SYSTEM, Text('/bin/sh'), env=Map.of(VERSION=Text('2')))
  graph = DerivationGraph(STORE)
  graph.add(first)
  graph.add(second)
  assert graph.hash(first) != graph.hash(second)
  assert graph.output_paths(first)['out'] != graph.output_paths(second)['out']


def test_hash_is_independent_of_input_drv_paths() -> None:
  def build(store_dir: str) -> tuple[DerivationGraph, Derivation]:
    graph = DerivationGraph(store_dir)
    base_path = graph.add(base_derivation())
    dependent = Derivation(
      'dependent',
      SYSTEM,
      Text('/bin/sh'),
      input_drvs=Map([(base_path, frozenset({'out'}))]),
      env=Map.of(VERSION=Text('1')),
    )
    graph.add(dependent)
    return graph, dependent

  first_graph, first = build('/sods/store')
  second_graph, second = build('/elsewhere/store')
  assert first_graph.hash(first) == second_graph.hash(second)
  assert (
    first_graph.output_paths(first)['out'] != second_graph.output_paths(second)['out']
  )


def test_hash_depends_on_input_source_paths() -> None:
  def build(store_dir: str) -> tuple[DerivationGraph, Derivation]:
    graph = DerivationGraph(store_dir)
    source = StorePath('a' * 32, 'source', store_dir)
    derivation = Derivation(
      'pkg',
      SYSTEM,
      Text('/bin/sh'),
      input_srcs=frozenset({source}),
    )
    graph.add(derivation)
    return graph, derivation

  first_graph, first = build('/sods/store')
  second_graph, second = build('/elsewhere/store')
  assert first_graph.hash(first) != second_graph.hash(second)


def test_hash_form_sorts_inputs_by_hashed_key() -> None:
  first = fake_path('0', 'first')
  second = fake_path('1', 'second')
  derivation = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/sh'),
    input_drvs=Map(
      [
        (first, frozenset({'out'})),
        (second, frozenset({'out'})),
      ]
    ),
  )
  payload = hash_bytes(
    derivation,
    {'out': ''},
    {first: 'sha256:ff', second: 'sha256:00'},
  )
  assert payload.index(b'sha256:00') < payload.index(b'sha256:ff')


def test_output_order_does_not_change_identity() -> None:
  first = Derivation(
    'pkg',
    SYSTEM,
    Text('/bin/sh'),
    outputs=(Output('out'), Output('bin')),
  )
  second = Derivation(
    'pkg',
    SYSTEM,
    Text('/bin/sh'),
    outputs=(Output('bin'), Output('out')),
  )
  assert first == second
  assert first.outputs == (Output('bin'), Output('out'))

  graph = DerivationGraph(STORE)
  graph.add(first)
  graph.add(second)
  assert graph.hash(first) == graph.hash(second)
  assert graph.output_paths(first) == graph.output_paths(second)


def test_hash_replaces_input_drv_paths_with_hashes() -> None:
  graph = DerivationGraph(STORE)
  base_path = graph.add(base_derivation())
  dependent = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/sh'),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
  )
  payload = hash_bytes(
    dependent, {'out': ''}, {base_path: str(graph.hash(base_derivation()))}
  )
  assert str(base_path).encode() not in payload
  assert str(graph.hash(base_derivation())).encode() in payload


def test_hash_masks_input_addressed_output_paths() -> None:
  derivation = Derivation('pkg', SYSTEM, Text('/bin/sh'))
  graph = DerivationGraph(STORE)
  graph.add(derivation)
  path = graph.output_paths(derivation)['out']
  payload = hash_bytes(derivation, {'out': ''}, {})
  assert path.hash_part.encode() not in payload

  fixed = Derivation(
    'source',
    SYSTEM,
    Text('/bin/sh'),
    outputs=(Output('out', OutputKind.FIXED, sha256(b'payload')),),
  )
  graph.add(fixed)
  fixed_path = graph.output_paths(fixed)['out']
  payload = hash_bytes(fixed, {'out': str(fixed_path)}, {})
  assert fixed_path.hash_part.encode() in payload


def test_text_references_must_be_inputs() -> None:
  graph = DerivationGraph(STORE)
  base_path = graph.add(base_derivation())
  base_out = graph.output_paths(base_derivation())['out']
  builder = Text(str(base_out), frozenset({base_out}))

  covered = Derivation(
    'covered',
    SYSTEM,
    builder,
    input_drvs=Map([(base_path, frozenset({'out'}))]),
  )
  graph.add(covered)

  missing = Derivation('missing', SYSTEM, builder)
  with pytest.raises(ContextError):
    graph.add(missing)


def test_unknown_input_derivations_are_rejected() -> None:
  unknown = fake_path('f', 'unknown')
  derivation = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/sh'),
    input_drvs=Map([(unknown, frozenset({'out'}))]),
  )
  with pytest.raises(UnknownDerivation):
    DerivationGraph(STORE).add(derivation)


def test_requested_outputs_must_exist_on_the_input() -> None:
  graph = DerivationGraph(STORE)
  base_path = graph.add(base_derivation())
  derivation = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/sh'),
    input_drvs=Map([(base_path, frozenset({'dev'}))]),
  )
  with pytest.raises(InvalidDerivation):
    graph.add(derivation)


def test_canonical_round_trip() -> None:
  graph = DerivationGraph(STORE)
  base_path = graph.add(base_derivation())
  source = fake_path('a', 'source')
  allowed = fake_path('b', 'allowed')
  derivation = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/bash'),
    args=(Text('-c'), Text('echo hello')),
    env=Map.of(VERSION=Text('1')),
    outputs=(Output('out'), Output('bin')),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
    input_srcs=frozenset({source, allowed}),
    allowed_references=frozenset({allowed}),
    substitutable=False,
    timeout=60,
    cores=4,
    local_build=True,
    sandbox=False,
    impure_host_toolchain=True,
  )
  graph.add(derivation)
  paths = graph.output_paths(derivation)
  data = drv_bytes(derivation, {name: str(path) for name, path in paths.items()})
  restored = read_drv(data)

  assert restored.name == derivation.name
  assert restored.system == derivation.system
  assert restored.builder.value == derivation.builder.value
  assert restored.args == derivation.args
  assert restored.env == derivation.env
  assert restored.outputs == derivation.outputs
  assert restored.input_drvs == derivation.input_drvs
  assert restored.input_srcs == derivation.input_srcs
  assert restored.allowed_references == derivation.allowed_references
  assert restored.timeout == derivation.timeout
  assert restored.cores == derivation.cores
  assert restored.impure_host_toolchain is True
  assert drv_bytes(restored, {name: str(path) for name, path in paths.items()}) == data


def test_write_drv_through_the_store(tmp_path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    graph = DerivationGraph(store.store_dir)
    base = base_derivation()
    base_path = graph.add(base)
    graph.write_drv(store, base)

    dependent = Derivation(
      'dependent',
      SYSTEM,
      Text('/bin/sh'),
      input_drvs=Map([(base_path, frozenset({'out'}))]),
    )
    graph.add(dependent)
    drv_path = graph.write_drv(store, dependent)
    assert drv_path == graph.drv_path(dependent)

    info = store.query_path_info(drv_path)
    assert info is not None
    assert info.references == frozenset({base_path})
    content = Path(drv_path.path).read_bytes()
    paths = graph.output_paths(dependent)
    assert content == drv_bytes(
      dependent, {name: str(path) for name, path in paths.items()}
    )


def test_allowed_references_must_be_inputs() -> None:
  graph = DerivationGraph(STORE)
  source = fake_path('a', 'source')
  stranger = fake_path('b', 'stranger')

  invalid = Derivation(
    'pkg',
    SYSTEM,
    Text('/bin/sh'),
    input_srcs=frozenset({source}),
    allowed_references=frozenset({stranger}),
  )
  with pytest.raises(InvalidDerivation, match='not inputs'):
    graph.add(invalid)

  allowed = Derivation(
    'pkg',
    SYSTEM,
    Text('/bin/sh'),
    input_srcs=frozenset({source}),
    allowed_references=frozenset({source}),
  )
  graph.add(allowed)


def test_allowed_references_are_written_as_drv_references(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    payload = tmp_path / 'payload'
    payload.write_bytes(b'payload')
    base_out = store.add_path_to_store('payload', payload, recursive=False)

    base = Derivation(
      'payload',
      SYSTEM,
      Text('/bin/sh'),
      outputs=(Output('out', OutputKind.FIXED, sha256(b'payload')),),
    )
    graph = DerivationGraph(store.store_dir)
    base_path = graph.add(base)
    assert graph.output_paths(base)['out'] == base_out
    graph.write_drv(store, base)

    dependent = Derivation(
      'dependent',
      SYSTEM,
      Text('/bin/sh'),
      input_drvs=Map([(base_path, frozenset({'out'}))]),
      allowed_references=frozenset({base_out}),
    )
    graph.add(dependent)
    drv_path = graph.write_drv(store, dependent)

    info = store.query_path_info(drv_path)
    assert info is not None
    assert info.references == frozenset({base_path, base_out})


def test_derivation_validation() -> None:
  with pytest.raises(InvalidDerivation):
    Derivation('bad/name', SYSTEM, Text('/bin/sh'))
  with pytest.raises(InvalidDerivation):
    Derivation('pkg', SYSTEM, Text('/bin/sh'), outputs=(Output('out'), Output('out')))
  with pytest.raises(InvalidDerivation):
    Derivation(
      'pkg',
      SYSTEM,
      Text('/bin/sh'),
      outputs=(
        Output('out', OutputKind.FIXED, sha256(b'x')),
        Output('bin'),
      ),
    )
  with pytest.raises(InvalidDerivation):
    Derivation(
      'pkg',
      SYSTEM,
      Text('/bin/sh'),
      outputs=(Output('bin', OutputKind.FIXED, sha256(b'x')),),
    )
  with pytest.raises(InvalidDerivation):
    Derivation('pkg', SYSTEM, Text('/bin/sh'), env=Map([('A=B', Text('x'))]))
  with pytest.raises(InvalidDerivation):
    Derivation('pkg', SYSTEM, Text('/bin/sh'), timeout=-1)
  with pytest.raises(InvalidDerivation):
    Derivation('pkg', SYSTEM, Text('/bin/sh'), cores=0)


def test_input_and_source_sets_must_be_disjoint() -> None:
  path = fake_path('a', 'both')
  with pytest.raises(InvalidDerivation):
    Derivation(
      'pkg',
      SYSTEM,
      Text('/bin/sh'),
      input_drvs=Map([(path, frozenset({'out'}))]),
      input_srcs=frozenset({path}),
    )
