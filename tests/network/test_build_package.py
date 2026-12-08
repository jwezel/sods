'''C3s builds of the converted packages that work with the host toolchain.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import package_by_name
from sods.store.store import LocalStore

pytestmark = [pytest.mark.network, pytest.mark.slow]

PACKAGES = ('hello', 'zlib', 'sqlite')


@pytest.mark.skipif(
  shutil.which('bwrap') is None
  or shutil.which('gcc') is None
  or shutil.which('make') is None
  or shutil.which('tar') is None,
  reason='bubblewrap, gcc, make, and tar are required',
)
@pytest.mark.parametrize('name', PACKAGES)
def test_build_converted_package(name: str, tmp_path: Path) -> None:
  package = package_by_name(name)
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    plan = PackagePlan(store)
    derivation = plan.derivation(package)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=tmp_path / 'log')
    result = engine.build(derivation)
    output = Path(result.outputs['out'].path)
    assert output.exists()
    assert store.verify() == ()

    checked = engine.build(derivation, check=True)
    assert checked.built is True
    assert checked.outputs == result.outputs

    if name == 'hello':
      run = subprocess.run(
        [str(output / 'bin/hello'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'hello' in run.stdout.lower()
    elif name == 'sqlite':
      assert (output / 'bin/sqlite3').exists()
    elif name == 'zlib':
      assert (output / 'lib/libz.a').exists()
