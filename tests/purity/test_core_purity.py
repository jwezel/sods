from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).parents[2] / 'src'

SCRIPT = '''
import sys

from sods.core.hashing import Hash
from sods.core.storepath import fixed_output_path
from sods.core.text import Text

def deny(event, arguments):
    if event in {
        "open",
        "socket.connect",
        "socket.bind",
        "socket.getaddrinfo",
        "subprocess.Popen",
        "os.system",
    }:
        raise RuntimeError(f"impure operation during evaluation: {event}")

sys.addaudithook(deny)

source_hash = Hash.from_base32("183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd")
path = fixed_output_path("hello-2.12.3.tar.gz", source_hash, store_dir="/nix/store")
text = Text("/build") / path
assert str(text).endswith("-hello-2.12.3.tar.gz")
assert str(path).startswith("/nix/store/wj7phsmi7ncidl8k00p489krqss7n9sd-")
print("ok")
'''


def test_core_evaluation_performs_no_io() -> None:
  environment = os.environ | {'PYTHONPATH': str(SRC)}
  result = subprocess.run(
    [sys.executable, '-c', SCRIPT],
    capture_output=True,
    text=True,
    env=environment,
    check=False,
  )
  assert result.returncode == 0, result.stderr
  assert result.stdout.strip() == 'ok'
