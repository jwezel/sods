'''Network test for the first pure package.

The bootstrap chain is expensive, so this test reuses a prepared store named by
``SODS_PURE_STORE``/``SODS_PURE_DB`` instead of rebuilding it in a temporary
store.  The offline conversion test already checks the package definition.
'''

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs.packages.hello import hello
from sods.store.store import LocalStore

pytestmark = pytest.mark.network


@pytest.mark.skipif(
  not os.environ.get('SODS_PURE_STORE') or not os.environ.get('SODS_PURE_DB'),
  reason='set SODS_PURE_STORE and SODS_PURE_DB to a prepared bootstrap store',
)
def test_pure_hello_uses_the_store_glibc() -> None:
  store = LocalStore(os.environ['SODS_PURE_STORE'], Path(os.environ['SODS_PURE_DB']))
  try:
    plan = PackagePlan(store)
    derivation = plan.derivation(hello)
    engine = BuildEngine(store, plan.graph, BwrapSandbox())
    result = engine.build(derivation)
    checked = engine.build(derivation, check=True)
    assert checked.built is True
    output = Path(result.outputs['out'].path)
    run = subprocess.run(
      [str(output / 'bin/hello')],
      capture_output=True,
      text=True,
      check=True,
    )
    assert run.stdout == 'Hello, world!\n'
    header = subprocess.run(
      ['readelf', '-l', str(output / 'bin/hello')],
      capture_output=True,
      text=True,
      check=True,
    ).stdout
    interpreter = [
      line for line in header.splitlines() if 'Requesting program interpreter' in line
    ]
    assert interpreter
    assert store.store_dir in interpreter[0]
    loaded = subprocess.run(
      [str(output / 'bin/hello')],
      capture_output=True,
      text=True,
      check=True,
      env={**os.environ, 'LD_TRACE_LOADED_OBJECTS': '1'},
    )
    for line in loaded.stdout.splitlines():
      if '=>' in line:
        target = line.split('=>', 1)[1].split('(', 1)[0].strip()
        assert target.startswith(store.store_dir), target
  finally:
    store.close()
