from __future__ import annotations

import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SRC = Path(__file__).parents[2] / 'src'

SCRIPT = '''
import hashlib
from sods.core.canon import write_canonical
from sods.pkgs import PACKAGES

payload = write_canonical([PACKAGES[name] for name in PACKAGES.keys()])
print(hashlib.sha256(payload).hexdigest())
'''


def _seed_digest(seed: str) -> str:
  environment = os.environ | {
    'PYTHONHASHSEED': seed,
    'PYTHONPATH': str(SRC),
  }
  result = subprocess.run(
    [sys.executable, '-c', SCRIPT],
    capture_output=True,
    text=True,
    env=environment,
    check=False,
  )
  assert result.returncode == 0, result.stderr
  return result.stdout.strip()


def _seed_digests(seeds: tuple[str, ...]) -> set[str]:
  with ThreadPoolExecutor(max_workers=len(seeds)) as executor:
    return set(executor.map(_seed_digest, seeds))


def test_hashseed_seed_processes_run_concurrently(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  barrier = threading.Barrier(3, timeout=5)
  seen: list[str] = []

  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[str]:
    environment = kwargs['env']
    assert isinstance(environment, dict)
    seed = environment['PYTHONHASHSEED']
    assert isinstance(seed, str)
    seen.append(seed)
    barrier.wait()
    return subprocess.CompletedProcess(command, 0, 'digest\n', '')

  monkeypatch.setattr(subprocess, 'run', fake_run)
  assert _seed_digests(('1', '2', '3')) == {'digest'}
  assert sorted(seen) == ['1', '2', '3']


@pytest.mark.slow
def test_package_set_is_independent_of_hash_randomisation() -> None:
  assert len(_seed_digests(('1', '2', '3'))) == 1
