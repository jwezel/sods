from __future__ import annotations

import os
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from sods.core.text import Text
from sods.core.values import Map
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine
from sods.engine.errors import BuildError, SandboxError
from sods.engine.sandbox import BwrapSandbox, BuildUser, SandboxSpec
from sods.store.store import LocalStore

pytestmark = pytest.mark.skipif(
  shutil.which('bwrap') is None, reason='bubblewrap is required'
)

SYSTEM = 'x86_64-linux'


@pytest.fixture
def store(tmp_path: Path) -> Iterator[LocalStore]:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def host_derivation(name: str, script: str) -> Derivation:
  return Derivation(
    name,
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), Text(script)),
    impure_host_toolchain=True,
    substitutable=False,
  )


def test_build_user_parse() -> None:
  assert BuildUser.parse('builder:1001:1002') == BuildUser('builder', 1001, 1002)
  assert BuildUser.parse('1001:1002') == BuildUser('build', 1001, 1002)
  for invalid in ('0:0', 'bad', 'a:b:c:d'):
    with pytest.raises(SandboxError):
      BuildUser.parse(invalid)
  with pytest.raises(SandboxError):
    BuildUser('root', 0, 1)


def test_build_user_drops_privileges_in_order(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  calls: list[tuple[str, object]] = []
  monkeypatch.setattr(
    os, 'setgroups', lambda groups: calls.append(('setgroups', groups))
  )
  monkeypatch.setattr(os, 'setgid', lambda gid: calls.append(('setgid', gid)))
  monkeypatch.setattr(os, 'setuid', lambda uid: calls.append(('setuid', uid)))
  sandbox = BwrapSandbox(build_user=BuildUser('builder', 1001, 1002))
  sandbox._prepare()
  assert calls == [
    ('setgroups', [1002]),
    ('setgid', 1002),
    ('setuid', 1001),
  ]


@pytest.mark.skipif(os.geteuid() == 0, reason='needs an unprivileged uid')
def test_build_tree_is_shared_with_the_build_user(
  store: LocalStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  reclaimed: list[Path] = []
  monkeypatch.setattr(os, 'lchown', lambda path, uid, gid: reclaimed.append(Path(path)))

  class RecordingSandbox:
    def __init__(self, user: BuildUser) -> None:
      self.build_user = user

    def run(self, spec: SandboxSpec, log_path: Path) -> int:
      for staging, _final in spec.output_mounts:
        (staging / 'nested').mkdir()
        (staging / 'nested' / 'data').write_text('ok')
      log_path.parent.mkdir(parents=True, exist_ok=True)
      log_path.write_text('build\n')
      return 0

  user = BuildUser('builder', os.geteuid(), os.getegid())
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation('shared-build', 'mkdir -p "$out"')
  graph.add(derivation)
  engine = BuildEngine(store, graph, RecordingSandbox(user), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  output = Path(result.outputs['out'].path)
  assert (output / 'nested' / 'data').read_text() == 'ok'
  assert {'nested', 'data'} <= {path.name for path in reclaimed}
  assert store.verify() == ()


def test_build_writes_and_registers_an_output(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation(
    'hello-build', 'mkdir -p "$out"; printf hello > "$out/hello"'
  )
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

  result = engine.build(derivation)
  assert result.built
  assert result.log_path is not None and result.log_path.exists()
  output = result.outputs['out']
  assert store.is_valid_path(output)
  assert (Path(output.path) / 'hello').read_text() == 'hello'

  info = store.query_path_info(output)
  assert info is not None
  assert info.deriver == graph.drv_path(derivation)
  assert info.deriver is not None
  assert store.is_valid_path(info.deriver)
  assert info.ultimate is True
  assert store.verify() == ()


def test_second_build_is_a_noop(store: LocalStore, tmp_path: Path) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation('noop', 'mkdir -p "$out"; printf data > "$out/file"')
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

  first = engine.build(derivation)
  second = engine.build(derivation)
  assert first.built is True
  assert second.built is False
  assert second.outputs == first.outputs
  assert second.log_path is None


def test_check_rebuilds_without_changing_the_store(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation(
    'checkable', 'mkdir -p "$out"; printf stable > "$out/file"'
  )
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

  built = engine.build(derivation)
  checked = engine.build(derivation, check=True)
  assert checked.built is True
  assert checked.outputs == built.outputs
  assert store.query_path_info(built.outputs['out']) is not None


def test_failed_build_is_not_registered(store: LocalStore, tmp_path: Path) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation('failing', 'exit 7')
  graph.add(derivation)
  output = graph.output_paths(derivation)['out']
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

  with pytest.raises(BuildError, match='status 7'):
    engine.build(derivation)
  assert not store.is_valid_path(output)
  assert not Path(output.path).exists()
  assert list((tmp_path / 'log').glob('*.log'))


@pytest.mark.parametrize('leftover', ('placeholder', 'unregistered-tree'))
def test_killed_build_leftover_output_is_rebuilt(
  store: LocalStore, tmp_path: Path, leftover: str
) -> None:
  '''A hard-killed build leaves an invalid output path that must not block it.'''
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation(
    'leftover-build', 'mkdir -p "$out"; printf hello > "$out/hello"'
  )
  graph.add(derivation)
  output = graph.output_paths(derivation)['out']
  path = Path(output.path)
  if leftover == 'placeholder':
    path.mkdir(parents=True)
  else:
    (path / 'partial').mkdir(parents=True)
    (path / 'partial' / 'junk').write_text('junk')
  assert not store.is_valid_path(output)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

  result = engine.build(derivation)
  assert result.built
  assert store.is_valid_path(output)
  assert (path / 'hello').read_text() == 'hello'
  assert not (path / 'partial').exists()


def test_impure_build_must_not_be_substitutable(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = Derivation(
    'impure',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), Text('exit 0')),
    impure_host_toolchain=True,
    substitutable=True,
  )
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  with pytest.raises(BuildError, match='non-substitutable'):
    engine.build(derivation)


def test_dependencies_are_built_and_referenced(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  base = host_derivation('base', 'mkdir -p "$out"; printf payload > "$out/payload"')
  base_path = graph.add(base)
  base_out = graph.output_paths(base)['out']

  script = Text(
    f'mkdir -p "$out"; ln -s {base_out}/payload "$out/link"',
    frozenset({base_out}),
  )
  dependent = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), script),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(dependent)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

  result = engine.build(dependent)
  link = Path(result.outputs['out'].path) / 'link'
  assert link.is_symlink()
  assert os.readlink(link) == f'{base_out}/payload'
  info = store.query_path_info(result.outputs['out'])
  assert info is not None
  assert base_out in info.references
  assert store.closure([result.outputs['out']]) == frozenset(
    {base_out, result.outputs['out']}
  )


def test_allowed_references_are_enforced(store: LocalStore, tmp_path: Path) -> None:
  graph = DerivationGraph(store.store_dir)
  base = host_derivation(
    'base-allowed', 'mkdir -p "$out"; printf payload > "$out/payload"'
  )
  base_path = graph.add(base)
  base_out = graph.output_paths(base)['out']

  script = Text(
    f'mkdir -p "$out"; ln -s {base_out}/payload "$out/link"',
    frozenset({base_out}),
  )
  dependent = Derivation(
    'dependent-allowed',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), script),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
    allowed_references=frozenset({base_out}),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(dependent)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(dependent)
  assert store.is_valid_path(result.outputs['out'])

  forbidden = Derivation(
    'dependent-forbidden',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), script),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
    allowed_references=frozenset(),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(forbidden)
  with pytest.raises(BuildError, match='not allowed'):
    engine.build(forbidden)


def test_undeclared_store_references_are_rejected(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  base = host_derivation(
    'base-undeclared', 'mkdir -p "$out"; printf payload > "$out/payload"'
  )
  graph.add(base)
  base_out = graph.output_paths(base)['out']
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  engine.build(base)

  # The script mentions base_out as a plain string, without input_drvs or
  # context.  The host bridge can see it; the engine must reject the ref.
  script = Text(f'mkdir -p "$out"; ln -s {base_out}/payload "$out/link"')
  dependent = Derivation(
    'undeclared',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), script),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(dependent)
  with pytest.raises(BuildError, match='undeclared'):
    engine.build(dependent)

  output = graph.output_paths(dependent)['out']
  assert not store.is_valid_path(output)
  assert not Path(output.path).exists()


def test_input_addressed_outputs_may_reference_themselves(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation(
    'self-reference',
    'mkdir -p "$out"; printf "%s" "$out" > "$out/self"',
  )
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  output = result.outputs['out']
  info = store.query_path_info(output)
  assert info is not None
  assert output in info.references
  assert store.verify() == ()


def test_build_exposes_input_closure_libraries_on_loader_path(
  store: LocalStore, tmp_path: Path
) -> None:
  # A build tool from an input (cmake) needs its own dependency libraries
  # (libssl) at runtime; they are not direct inputs of the consumer and SODS
  # outputs carry no RUNPATH, so the engine puts the input closure's library
  # directories on LD_LIBRARY_PATH.
  graph = DerivationGraph(store.store_dir)
  libc = host_derivation(
    'libc-closure', 'mkdir -p "$out/lib"; : > "$out/lib/libc.so.6"'
  )
  libc_path = graph.add(libc)
  libc_out = graph.output_paths(libc)['out']
  hidden = host_derivation(
    'hidden-lib', 'mkdir -p "$out/lib"; printf hidden > "$out/lib/libssl.so.3"'
  )
  hidden_path = graph.add(hidden)
  hidden_out = graph.output_paths(hidden)['out']
  direct = host_derivation(
    'direct-lib', 'mkdir -p "$out/lib"; printf direct > "$out/lib/libfoo.so"'
  )
  direct_path = graph.add(direct)
  direct_out = graph.output_paths(direct)['out']
  tool = Derivation(
    'closure-tool',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), Text('mkdir -p "$out"')),
    input_drvs=Map([(hidden_path, frozenset({'out'}))]),
    impure_host_toolchain=True,
    substitutable=False,
  )
  tool_path = graph.add(tool)
  consumer = Derivation(
    'closure-consumer',
    SYSTEM,
    Text('/bin/sh'),
    args=(
      Text('-c'),
      Text('mkdir -p "$out"; printf "%s" "$LD_LIBRARY_PATH" >&2'),
    ),
    input_drvs=Map(
      [
        (tool_path, frozenset({'out'})),
        (direct_path, frozenset({'out'})),
        (libc_path, frozenset({'out'})),
      ]
    ),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(consumer)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(consumer)
  assert result.log_path is not None
  entries = result.log_path.read_text().split(':')
  assert f'{hidden_out}/lib' in entries
  assert f'{direct_out}/lib' in entries
  assert entries.index(f'{direct_out}/lib') < entries.index(f'{hidden_out}/lib')
  assert f'{libc_out}/lib' not in entries


def test_build_may_reference_input_closure_paths(
  store: LocalStore, tmp_path: Path
) -> None:
  # The input closure libraries are exposed on LD_LIBRARY_PATH, so build tools
  # can record those transitive paths in their output (Python writes
  # LD_LIBRARY_PATH into RUNSHARED/_sysconfigdata).  Such references belong to
  # the known input closure and are accepted.
  graph = DerivationGraph(store.store_dir)
  base = host_derivation(
    'closure-reference-base',
    'mkdir -p "$out/lib"; printf payload > "$out/lib/payload"',
  )
  base_path = graph.add(base)
  base_out = graph.output_paths(base)['out']
  tool = Derivation(
    'closure-reference-tool',
    SYSTEM,
    Text('/bin/sh'),
    args=(Text('-c'), Text('mkdir -p "$out"')),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
    impure_host_toolchain=True,
    substitutable=False,
  )
  tool_path = graph.add(tool)
  consumer = Derivation(
    'closure-reference-consumer',
    SYSTEM,
    Text('/bin/sh'),
    args=(
      Text('-c'),
      Text(f'mkdir -p "$out"; printf "%s" "{base_out}/lib" > "$out/path"'),
    ),
    input_drvs=Map([(tool_path, frozenset({'out'}))]),
    impure_host_toolchain=True,
    substitutable=False,
  )
  graph.add(consumer)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(consumer)
  info = store.query_path_info(result.outputs['out'])
  assert info is not None
  assert base_out in info.references


def test_build_sets_source_date_epoch_at_the_zip_timestamp_floor(
  store: LocalStore, tmp_path: Path
) -> None:
  # zip archives cannot encode timestamps before 1980; SOURCE_DATE_EPOCH must
  # be at least 1980-01-01T00:00:00Z so setuptools and other zip producers
  # accept the reproducible mtime instead of raising ValueError.
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation(
    'archive-epoch',
    'mkdir -p "$out"; printf "%s" "$SOURCE_DATE_EPOCH" >&2',
  )
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  assert result.log_path is not None
  assert result.log_path.read_text().strip() == '315532800'


def test_build_without_input_libraries_leaves_loader_path_unset(
  store: LocalStore, tmp_path: Path
) -> None:
  graph = DerivationGraph(store.store_dir)
  derivation = host_derivation(
    'no-libraries',
    'mkdir -p "$out"; printf "%s" "${LD_LIBRARY_PATH:-unset}" >&2',
  )
  graph.add(derivation)
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  assert result.log_path is not None
  assert result.log_path.read_text().strip() == 'unset'
