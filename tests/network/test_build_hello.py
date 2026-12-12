'''End-to-end M3 build of GNU hello with the host-toolchain bridge.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import shutil
import subprocess
import urllib.request
from pathlib import Path

import pytest

from sods.core.hashing import sha256
from sods.core.text import Text
from sods.core.values import Map
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.store.store import LocalStore

pytestmark = [pytest.mark.network, pytest.mark.slow]

HELLO_URL = 'https://mirrors.kernel.org/gnu/hello/hello-2.12.3.tar.gz'
HELLO_SHA256 = '183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd'

SCRIPT = '''
set -eu
mkdir -p build
cd build
tar xf "$src"
cd hello-2.12.3
./configure --prefix="$out"
make -j1
make install
'''


@pytest.mark.skipif(
  shutil.which('bwrap') is None
  or shutil.which('gcc') is None
  or shutil.which('make') is None
  or shutil.which('tar') is None,
  reason='bubblewrap, gcc, make, and tar are required',
)
def test_build_gnu_hello(tmp_path: Path) -> None:
  with urllib.request.urlopen(HELLO_URL, timeout=120) as response:
    payload = response.read()
  assert sha256(payload).base32() == HELLO_SHA256

  source_file = tmp_path / 'hello-2.12.3.tar.gz'
  source_file.write_bytes(payload)

  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    source = store.add_path_to_store(
      'hello-2.12.3.tar.gz', source_file, recursive=False
    )
    derivation = Derivation(
      'hello-2.12.3',
      'x86_64-linux',
      Text('/bin/sh'),
      args=(Text('-c'), Text(SCRIPT)),
      env=Map([('src', Text(str(source), frozenset({source})))]),
      input_srcs=frozenset({source}),
      impure_host_toolchain=True,
      substitutable=False,
    )
    graph = DerivationGraph(store.store_dir)
    graph.add(derivation)
    engine = BuildEngine(store, graph, BwrapSandbox(), log_dir=tmp_path / 'log')

    result = engine.build(derivation)
    hello = Path(result.outputs['out'].path) / 'bin/hello'
    assert hello.exists()

    run = subprocess.run(
      [str(hello), '--version'], capture_output=True, text=True, check=False
    )
    assert run.returncode == 0
    assert 'hello' in run.stdout.lower()

    checked = engine.build(derivation, check=True)
    assert checked.built is True
    assert checked.outputs == result.outputs
