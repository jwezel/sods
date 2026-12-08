from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).parents[2] / 'src'

SCRIPT = '''
import hashlib
from sods.core.canon import write_canonical
from sods.pkgs import PACKAGES

payload = write_canonical([PACKAGES[name] for name in PACKAGES.keys()])
print(hashlib.sha256(payload).hexdigest())
'''


def test_package_set_is_independent_of_hash_randomisation() -> None:
  digests: set[str] = set()
  for seed in ('1', '2', '3'):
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
    digests.add(result.stdout.strip())
  assert len(digests) == 1
