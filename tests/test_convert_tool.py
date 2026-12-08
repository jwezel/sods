from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_convert_emits_an_explicit_host_bridge() -> None:
  result = subprocess.run(
    [sys.executable, str(ROOT / 'tools' / 'convert.py'), 'hello'],
    capture_output=True,
    text=True,
    check=False,
  )
  assert result.returncode == 0, result.stderr
  assert 'source=origin(' in result.stdout
  assert 'impure_host_toolchain=True' in result.stdout
