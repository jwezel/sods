'''Exercise the signed-cache publish/consume tool used by CI.'''

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_cache_roundtrip_tool(tmp_path: Path) -> None:
  repo = Path(__file__).resolve().parents[1]
  work = tmp_path / 'cache-work'
  completed = subprocess.run(
    [
      sys.executable,
      str(repo / 'tools' / 'cache_roundtrip.py'),
      'roundtrip',
      '--work-dir',
      str(work),
    ],
    capture_output=True,
    text=True,
    check=False,
    timeout=120,
  )
  assert completed.returncode == 0, completed.stderr
  assert 'published signed cache:' in completed.stdout
  assert 'consumed signed cache over HTTP:' in completed.stdout
  assert 'store verify: ok' in completed.stdout
  assert (work / 'publish' / 'public.key').is_file()
  assert (work / 'publish' / 'paths.json').is_file()
  assert list((work / 'publish' / 'cache').glob('*.narinfo'))
