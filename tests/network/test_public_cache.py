'''Public binary cache at cache.sods.dev.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import lzma
import urllib.error
import urllib.request

import pytest

from sods.core.hashing import sha256
from sods.subst.ed25519 import PublicKey
from sods.subst.narinfo import NarInfo

pytestmark = pytest.mark.network

BASE_URL = 'https://cache.sods.dev/'
KEY_NAME = 'sods-cache-1'
BASELINE_PATH = '/sods/store/1l47634r8fx39d135j8bdafbr1498jg5-bash-5.2.37-stage4'
BASELINE_NARINFO = '1l47634r8fx39d135j8bdafbr1498jg5.narinfo'


def _get(url: str) -> bytes:
  with urllib.request.urlopen(url, timeout=60) as response:
    assert response.status == 200
    return response.read()


def test_public_cache_serves_verified_baseline_narinfo() -> None:
  public_key = PublicKey(_get(BASE_URL + 'public.key'))
  narinfo = NarInfo.parse(_get(BASE_URL + BASELINE_NARINFO).decode('utf-8'))
  assert str(narinfo.store_path) == BASELINE_PATH
  assert narinfo.verify({KEY_NAME: public_key})
  assert narinfo.compression == 'xz'
  payload = _get(BASE_URL + narinfo.url)
  assert len(payload) == narinfo.file_size
  assert sha256(payload) == narinfo.file_hash
  nar = lzma.decompress(payload)
  assert len(nar) == narinfo.nar_size
  assert sha256(nar) == narinfo.nar_hash


def test_public_cache_rejects_writes() -> None:
  request = urllib.request.Request(BASE_URL + 'public.key', data=b'x', method='POST')
  with pytest.raises(urllib.error.HTTPError) as error:
    urllib.request.urlopen(request, timeout=30)
  assert error.value.code == 405
