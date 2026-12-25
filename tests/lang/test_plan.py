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
from sods.lang.plan import PackagePlan
from sods.pkgs.buildsystems import copy_build_system, trivial_build_system
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Phase, Phases, Shell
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


def test_plan_can_select_a_seed_compiler(store: LocalStore) -> None:
  package = Package(
    'trivial-cc',
    '1.0',
    build_system=trivial_build_system,
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM, cc='/seed/bin/gcc')
  derivation = plan.derivation(package)
  assert derivation.env['CC'].value == '/seed/bin/gcc'


def test_plan_exports_source_root(store: LocalStore) -> None:
  package = Package(
    'source-root-demo',
    '1.0',
    source_root='server',
    build_system=trivial_build_system,
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM)
  derivation = plan.derivation(package)
  assert derivation.env['SODS_SOURCE_ROOT'].value == 'server'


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


def test_build_exports_package_name_and_output_paths(
  store: LocalStore, tmp_path: Path
) -> None:
  package = Package(
    'outputs-demo',
    '1.0',
    build_system=trivial_build_system,
    phases=Phases.of(
      Phase(
        'install',
        (
          Shell(
            Text(
              'mkdir -p "$out"\n'
              'printf "%s\\n" "$SODS_OUTPUTS" > "$out/outputs"\n'
              'printf "%s\\n" "$SODS_PACKAGE" > "$out/package"\n'
              'printf "%s\\n" "$SODS_VERSION" > "$out/version"'
            )
          ),
        ),
      )
    ),
    outputs=('out', 'extra'),
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM)
  derivation = plan.derivation(package)
  engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=tmp_path / 'log')
  result = engine.build(derivation)
  out = Path(result.outputs['out'].path)
  assert (out / 'package').read_text().strip() == 'outputs-demo-1.0'
  assert (out / 'version').read_text().strip() == '1.0'
  expected = {
    result.outputs['out'].path,
    result.outputs['extra'].path,
  }
  assert set((out / 'outputs').read_text().splitlines()) == expected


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


def test_package_inputs_expose_every_output(store: LocalStore) -> None:
  base = Package(
    'multi-output-base',
    '1.0',
    build_system=trivial_build_system,
    outputs=('out', 'lib'),
    impure_host_toolchain=True,
  )
  dependent = Package(
    'multi-output-dependent',
    '1.0',
    build_system=trivial_build_system,
    inputs=(base,),
    impure_host_toolchain=True,
  )
  plan = PackagePlan(store, system=SYSTEM)
  base_paths = plan.graph.output_paths(plan.derivation(base))
  derivation = plan.derivation(dependent)
  assert base_paths['out'].path in derivation.env['PATH'].value
  assert base_paths['lib'].path in derivation.env['PATH'].value
  assert f'{base_paths["out"].path}/bin' in derivation.env['PATH'].value
  assert f'{base_paths["lib"].path}/bin' in derivation.env['PATH'].value
  inputs = derivation.env['SODS_INPUTS'].value
  assert f'multi-output-base={base_paths["out"].path}' in inputs
  assert f'multi-output-base-1.0={base_paths["out"].path}' in inputs
  assert f'multi-output-base-lib={base_paths["lib"].path}' in inputs
  assert f'multi-output-base-1.0-lib={base_paths["lib"].path}' in inputs


def test_pure_packages_need_an_explicit_builder(store: LocalStore) -> None:
  plan = PackagePlan(store, system=SYSTEM)
  with pytest.raises(PackageError, match='pure packages'):
    plan.derivation(Package('pure-demo', '1.0'))


def test_pure_packages_use_the_builder_input(store: LocalStore) -> None:
  base = Package(
    'base-shell',
    '1.0',
    build_system=trivial_build_system,
    impure_host_toolchain=True,
  )
  dependent = Package(
    'pure-dependent',
    '1.0',
    build_system=trivial_build_system,
    builder=base,
    inputs=(base,),
  )
  plan = PackagePlan(store, system=SYSTEM)
  derivation = plan.derivation(dependent)
  base_path = plan.graph.output_paths(plan.derivation(base))['out']
  assert derivation.impure_host_toolchain is False
  assert derivation.builder.value == f'{base_path.path}/bin/bash'
  assert derivation.env['PATH'].value == f'{base_path.path}/bin'
  assert base_path in derivation.builder.context
