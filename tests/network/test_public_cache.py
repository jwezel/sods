'''Public binary cache at cache.sods.dev.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import json
import lzma
import urllib.error
import urllib.request

import pytest

from sods.core.hashing import sha256
from sods.subst.ed25519 import PublicKey
from sods.subst.narinfo import NarInfo, parse_public_key

pytestmark = pytest.mark.network

BASE_URL = 'https://cache.sods.dev/'
KEY_NAME = 'sods-cache-1'
PUBLIC_KEY = 'sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ='
BASELINE_PATH = '/sods/store/1l47634r8fx39d135j8bdafbr1498jg5-bash-5.2.37-stage4'
BASELINE_NARINFO = '1l47634r8fx39d135j8bdafbr1498jg5.narinfo'


def _get(url: str) -> bytes:
  with urllib.request.urlopen(url, timeout=60) as response:
    assert response.status == 200
    return response.read()


def test_public_cache_serves_verified_baseline_narinfo() -> None:
  key_name, expected_key = parse_public_key(PUBLIC_KEY)
  served_key = PublicKey(_get(BASE_URL + 'public.key'))
  assert served_key == expected_key
  narinfo = NarInfo.parse(_get(BASE_URL + BASELINE_NARINFO).decode('utf-8'))
  assert str(narinfo.store_path) == BASELINE_PATH
  assert narinfo.verify({key_name: expected_key})
  assert narinfo.compression == 'xz'
  payload = _get(BASE_URL + narinfo.url)
  assert len(payload) == narinfo.file_size
  assert sha256(payload) == narinfo.file_hash
  nar = lzma.decompress(payload)
  assert len(nar) == narinfo.nar_size
  assert sha256(nar) == narinfo.nar_hash


def test_public_cache_manifest_lists_the_baseline() -> None:
  manifest = json.loads(_get(BASE_URL + 'paths.json').decode('utf-8'))
  assert manifest['key_name'] == KEY_NAME
  assert BASELINE_PATH in manifest['closure']
  assert manifest['outputs']['bash-stage4'] == BASELINE_PATH


def test_public_cache_publishes_trust_and_sources() -> None:
  trusted = _get(BASE_URL + 'trusted-public-keys').decode('utf-8')
  assert trusted.strip().splitlines() == [PUBLIC_KEY]
  manifest = json.loads(_get(BASE_URL + 'sources/SOURCES.json').decode('utf-8'))
  assert 'bash-5.2.37-stage4' in manifest['packages']
  assert 'glibc-2.41-stage4' in manifest['packages']
  by_name = {entry['name']: entry for entry in manifest['sources']}
  assert by_name['bash-5.2.tar.gz']['sha256'].startswith('sha256:')
  assert by_name['glibc-2.41.tar.xz']['sha256'].startswith('sha256:')
  request = urllib.request.Request(BASE_URL + 'sources/bash-5.2.tar.gz', method='HEAD')
  with urllib.request.urlopen(request, timeout=30) as response:
    assert response.status == 200
    assert int(response.headers['Content-Length']) > 0


@pytest.mark.parametrize('method', ['POST', 'PUT', 'DELETE'])
def test_public_cache_rejects_writes(method: str) -> None:
  data = None if method == 'DELETE' else b'x'
  request = urllib.request.Request(BASE_URL + 'public.key', data=data, method=method)
  with pytest.raises(urllib.error.HTTPError) as error:
    urllib.request.urlopen(request, timeout=30)
  assert error.value.code == 405
