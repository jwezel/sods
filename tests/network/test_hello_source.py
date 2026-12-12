'''C0 source-hash verification against a real Guix package.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import urllib.request

import pytest

from sods.core.hashing import sha256

HELLO_URL = 'https://mirrors.kernel.org/gnu/hello/hello-2.12.3.tar.gz'
GUIX_HELLO_SHA256 = '183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd'

pytestmark = pytest.mark.network


def test_gnu_hello_source_matches_guix_declared_hash() -> None:
  with urllib.request.urlopen(HELLO_URL, timeout=60) as response:
    payload = response.read()
  assert sha256(payload).base32() == GUIX_HELLO_SHA256
