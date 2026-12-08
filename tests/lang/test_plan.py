from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from sods.core.hashing import sha256
from sods.core.text import Text
from sods.core.values import Map
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan, ensure_origin
from sods.pkgs.buildsystems import copy_build_system, trivial_build_system
from sods.pkgs.errors import OriginError, PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.store.nar import dump_path
from sods.store.store import LocalStore

pytestmark = pytest.mark.skipif(
  shutil.which('bwrap') is None, reason='bubblewrap is required'
)

SYSTEM = 'x86_64-linux'


@pytest.fixture
def store(tmp_path: Path) -> Iterator[LocalStore]:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def test_trivial_package_builds(store: LocalStore, tmp_path: Path) -> None:
  package = Package(
    'trivial-demo',
    '1.0',
    build_system=trivial_build_system,
    env=Map.of(SODS_TRIVIAL_TEXT=Text('hello')),
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM)
  derivation = plan.derivation(package)
  graph = plan.graph
  engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  assert (Path(result.outputs['out'].path) / 'text').read_text().strip() == 'hello'


def test_local_source_copy_package_builds(store: LocalStore, tmp_path: Path) -> None:
  source_dir = tmp_path / 'source'
  source_dir.mkdir()
  (source_dir / 'data.txt').write_text('payload')
  source_hash = sha256(dump_path(source_dir))
  package = Package(
    'local-copy',
    '1.0',
    source=origin(
      'local-copy-1.0',
      source_hash,
      method='local',
      path=source_dir,
      recursive=True,
      directory=True,
    ),
    build_system=copy_build_system,
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM)
  derivation = plan.derivation(package)
  engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  assert (Path(result.outputs['out'].path) / 'data.txt').read_text() == 'payload'


def test_override_changes_the_derivation(store: LocalStore) -> None:
  first = Package(
    'variants', '1.0', env=Map.of(VERSION=Text('1')), impure_host_toolchain=True
  )
  second = first.override(version='2.0')
  plan = PackagePlan(store, system=SYSTEM)
  first_drv = plan.derivation(first)
  second_drv = plan.derivation(second)
  assert plan.graph.hash(first_drv) != plan.graph.hash(second_drv)
  assert (
    plan.graph.output_paths(first_drv)['out']
    != plan.graph.output_paths(second_drv)['out']
  )


def test_package_inputs_are_planned(store: LocalStore, tmp_path: Path) -> None:
  base = Package(
    'base-plan',
    '1.0',
    build_system=trivial_build_system,
    env=Map.of(SODS_TRIVIAL_TEXT=Text('base')),
    impure_host_toolchain=True,
  )
  dependent = Package(
    'dependent-plan',
    '1.0',
    build_system=trivial_build_system,
    inputs=(base,),
    env=Map.of(SODS_TRIVIAL_TEXT=Text('dependent')),
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM)
  derivation = plan.derivation(dependent)
  base_derivation = plan.derivation(base)
  assert plan.graph.drv_path(base_derivation) in derivation.input_drvs
  engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  assert store.is_valid_path(result.outputs['out'])
  assert store.is_valid_path(plan.graph.output_paths(base_derivation)['out'])


def test_pure_packages_need_an_explicit_builder(store: LocalStore) -> None:
  plan = PackagePlan(store, system=SYSTEM)
  with pytest.raises(PackageError, match='pure builds'):
    plan.derivation(Package('pure-demo', '1.0'))


def test_origin_hash_mismatch_is_an_origin_error(
  store: LocalStore, tmp_path: Path
) -> None:
  source = tmp_path / 'payload'
  source.write_bytes(b'payload')
  value = origin(
    'bad-hash-1.0',
    sha256(b'other'),
    method='local',
    path=source,
  )
  with pytest.raises(OriginError, match='hash mismatch'):
    ensure_origin(store, value)


def test_origin_fetch_failure_is_an_origin_error(store: LocalStore) -> None:
  value = origin(
    'bad-url-1.0',
    sha256(b'x'),
    url='file:///definitely/not/here',
  )
  with pytest.raises(OriginError, match='cannot fetch'):
    ensure_origin(store, value)


@pytest.mark.skipif(shutil.which('git') is None, reason='git is required')
def test_origin_git_failure_is_an_origin_error(store: LocalStore) -> None:
  value = origin(
    'bad-git-1.0',
    sha256(b'x'),
    url='file:///definitely/not/here',
    method='git-fetch',
    recursive=True,
    directory=True,
  )
  with pytest.raises(OriginError, match='git clone failed'):
    ensure_origin(store, value)


def test_recursive_origin_with_references_fails_cleanly(
  store: LocalStore, tmp_path: Path
) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  source = tmp_path / 'source'
  source.mkdir()
  (source / 'file').write_text(str(dependency))
  value = origin(
    'ref-source-1.0',
    sha256(dump_path(source)),
    method='local',
    path=source,
    recursive=True,
    directory=True,
  )
  with pytest.raises(OriginError, match='cannot add source'):
    ensure_origin(store, value)
