'''Network tests for the Guix bootstrap seed.'''

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from sods.bootstrap import bootstrap_source
from sods.core.hashing import sha256
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan, ensure_origin
from sods.pkgs.bootstrap import BOOTSTRAP_PACKAGES
from sods.pkgs.kernel import linux_kernel
from sods.pkgs.commencement import (
  gcc_4_9,
  gcc_5,
  gcc_7,
  gcc_10,
  gcc_12,
  gnu_make,
  python_3_11,
)
from sods.store.store import LocalStore

pytestmark = pytest.mark.network


def _bwrap() -> bool:
  return shutil.which('bwrap') is not None


def test_pinned_tarballs_fetch_and_verify(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    for name in ('bootstrap-linux-headers', 'bootstrap-binutils'):
      source = bootstrap_source(name)
      path = ensure_origin(store, source.origin())
      assert store.is_valid_path(path)
      assert sha256(Path(path.path).read_bytes()) == source.hash()


@pytest.mark.skipif(not _bwrap(), reason='bubblewrap is required')
def test_seed_builds_gcc_and_compiles_hello(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    plan = PackagePlan(store)
    engine = BuildEngine(
      store,
      plan.graph,
      BwrapSandbox(),
      log_dir=tmp_path / 'log',
    )
    outputs: dict[str, str] = {}
    for package in BOOTSTRAP_PACKAGES:
      result = engine.build(plan.derivation(package))
      outputs[package.name] = result.outputs['out'].path

    source = tmp_path / 'hello.c'
    source.write_text(
      '#include <stdio.h>\n'
      'int main(void) { puts("hello from the seed"); return 0; }\n'
    )
    binary = tmp_path / 'hello'
    environment = os.environ | {
      'PATH': ':'.join(
        f'{outputs[name]}/bin'
        for name in (
          'bootstrap-gcc',
          'bootstrap-binutils',
          'bootstrap-binaries',
        )
      )
    }
    compiled = subprocess.run(
      [f'{outputs["bootstrap-gcc"]}/bin/gcc', str(source), '-o', str(binary)],
      capture_output=True,
      env=environment,
      check=False,
    )
    assert compiled.returncode == 0, compiled.stderr.decode('utf-8', 'replace')
    run = subprocess.run([str(binary)], capture_output=True, check=False)
    assert run.returncode == 0
    assert run.stdout == b'hello from the seed\n'

    make_result = engine.build(plan.derivation(gnu_make))
    make = Path(make_result.outputs['out'].path) / 'bin' / 'make'
    version = subprocess.run([str(make), '--version'], capture_output=True, check=False)
    assert version.returncode == 0
    assert b'GNU Make 4.4.1' in version.stdout
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'Makefile').write_text('all:\n\t@echo make-works\n')
    built = subprocess.run([str(make)], cwd=project, capture_output=True, check=False)
    assert built.returncode == 0
    assert built.stdout == b'make-works\n'

    gcc_result = engine.build(plan.derivation(gcc_4_9))
    gcc = Path(gcc_result.outputs['out'].path) / 'bin' / 'gcc'
    source49 = tmp_path / 'hello49.c'
    source49.write_text(
      '#include <stdio.h>\n' 'int main(void) { puts("gcc49"); return 0; }\n'
    )
    binary49 = tmp_path / 'hello49'
    compiled49 = subprocess.run(
      [str(gcc), str(source49), '-o', str(binary49)],
      capture_output=True,
      check=False,
    )
    assert compiled49.returncode == 0, compiled49.stderr.decode('utf-8', 'replace')
    run49 = subprocess.run([str(binary49)], capture_output=True, check=False)
    assert run49.returncode == 0
    assert run49.stdout == b'gcc49\n'
    version49 = subprocess.run(
      [str(gcc), '--version'], capture_output=True, check=False
    )
    assert b'4.9.4' in version49.stdout

    gcc5_result = engine.build(plan.derivation(gcc_5))
    gcc5 = Path(gcc5_result.outputs['out'].path) / 'bin' / 'gcc'
    source55 = tmp_path / 'hello55.c'
    source55.write_text(
      '#include <stdio.h>\n' 'int main(void) { puts("gcc55"); return 0; }\n'
    )
    binary55 = tmp_path / 'hello55'
    compiled55 = subprocess.run(
      [str(gcc5), str(source55), '-o', str(binary55)],
      capture_output=True,
      check=False,
    )
    assert compiled55.returncode == 0, compiled55.stderr.decode('utf-8', 'replace')
    run55 = subprocess.run([str(binary55)], capture_output=True, check=False)
    assert run55.returncode == 0
    assert run55.stdout == b'gcc55\n'
    version55 = subprocess.run(
      [str(gcc5), '--version'], capture_output=True, check=False
    )
    assert b'5.5.0' in version55.stdout

    gcc7_result = engine.build(plan.derivation(gcc_7))
    gcc7 = Path(gcc7_result.outputs['out'].path) / 'bin' / 'gcc'
    source75 = tmp_path / 'hello75.c'
    source75.write_text(
      '#include <stdio.h>\n' 'int main(void) { puts("gcc75"); return 0; }\n'
    )
    binary75 = tmp_path / 'hello75'
    compiled75 = subprocess.run(
      [str(gcc7), str(source75), '-o', str(binary75)],
      capture_output=True,
      check=False,
    )
    assert compiled75.returncode == 0, compiled75.stderr.decode('utf-8', 'replace')
    run75 = subprocess.run([str(binary75)], capture_output=True, check=False)
    assert run75.returncode == 0
    assert run75.stdout == b'gcc75\n'
    version75 = subprocess.run(
      [str(gcc7), '--version'], capture_output=True, check=False
    )
    assert b'7.5.0' in version75.stdout

    gcc10_result = engine.build(plan.derivation(gcc_10))
    gcc10 = Path(gcc10_result.outputs['out'].path) / 'bin' / 'gcc'
    source105 = tmp_path / 'hello105.c'
    source105.write_text(
      '#include <stdio.h>\n' 'int main(void) { puts("gcc105"); return 0; }\n'
    )
    binary105 = tmp_path / 'hello105'
    compiled105 = subprocess.run(
      [str(gcc10), str(source105), '-o', str(binary105)],
      capture_output=True,
      check=False,
    )
    assert compiled105.returncode == 0, compiled105.stderr.decode('utf-8', 'replace')
    run105 = subprocess.run([str(binary105)], capture_output=True, check=False)
    assert run105.returncode == 0
    assert run105.stdout == b'gcc105\n'
    version105 = subprocess.run(
      [str(gcc10), '--version'], capture_output=True, check=False
    )
    assert b'10.5.0' in version105.stdout

    gcc12_result = engine.build(plan.derivation(gcc_12))
    gcc12 = Path(gcc12_result.outputs['out'].path) / 'bin' / 'gcc'
    source125 = tmp_path / 'hello125.c'
    source125.write_text(
      '#include <stdio.h>\n' 'int main(void) { puts("gcc125"); return 0; }\n'
    )
    binary125 = tmp_path / 'hello125'
    compiled125 = subprocess.run(
      [str(gcc12), str(source125), '-o', str(binary125)],
      capture_output=True,
      check=False,
    )
    assert compiled125.returncode == 0, compiled125.stderr.decode('utf-8', 'replace')
    run125 = subprocess.run([str(binary125)], capture_output=True, check=False)
    assert run125.returncode == 0
    assert run125.stdout == b'gcc125\n'
    version125 = subprocess.run(
      [str(gcc12), '--version'], capture_output=True, check=False
    )
    assert b'12.5.0' in version125.stdout

    python_result = engine.build(plan.derivation(python_3_11))
    python = Path(python_result.outputs['out'].path) / 'bin' / 'python3'
    ran = subprocess.run(
      [str(python), '-c', 'print("python works", 2 + 2)'],
      capture_output=True,
      check=False,
    )
    assert ran.returncode == 0, ran.stderr.decode('utf-8', 'replace')
    assert ran.stdout == b'python works 4\n'

    kernel_result = engine.build(plan.derivation(linux_kernel))
    kernel = Path(kernel_result.outputs['out'].path) / 'boot' / 'vmlinuz'
    assert kernel.is_file()
    assert kernel.stat().st_size > 500000
