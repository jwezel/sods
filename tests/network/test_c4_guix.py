'''A real C4 measurement against an installed Guix.

Guix's current ``zlib`` is still 1.3.1, so it lines up with the SODS
conversion without a pinned time-machine.  The test does not require the two
NAR hashes to match: it proves the harness builds both sides, runs the real
``guix hash -r`` oracle, and records a comparison.  Equality is tracked by the
roadmap, not by this oracle.
'''

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from sods.c4 import compare
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs.packages.zlib import zlib
from sods.store.store import LocalStore

pytestmark = [pytest.mark.network, pytest.mark.slow]


@pytest.mark.skipif(
  shutil.which('guix') is None
  or shutil.which('bwrap') is None
  or shutil.which('gcc') is None,
  reason='guix, bubblewrap, and gcc are required',
)
def test_c4_compares_a_sods_build_with_guix(tmp_path: Path) -> None:
  with LocalStore(str(tmp_path / 'sods-store'), tmp_path / 'db.sqlite') as store:
    plan = PackagePlan(store)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=tmp_path / 'log')
    built = engine.build(plan.derivation(zlib))
    sod_path = Path(built.outputs['out'].path)

  result = compare('guix', zlib.name, sod_path, build_timeout=600.0)
  assert result.guix_path.startswith('/gnu/store/')
  assert result.guix_hash.algorithm == result.sod_hash.algorithm
  assert isinstance(result.equal, bool)
