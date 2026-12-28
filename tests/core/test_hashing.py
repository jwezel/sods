from __future__ import annotations

from typing import cast

import pytest

from sods.core.canon import write_canonical
from sods.core.errors import SodsError
from sods.core.hashing import Hash, HashAlgorithm, compress, sha256

EMPTY_SHA256_HEX = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
EMPTY_SHA256_SRI = 'sha256-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU='
GUIX_HELLO_SHA256 = '183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd'


def test_sha256_of_empty_input() -> None:
  hashed = sha256(b'')
  assert hashed.hexdigest == EMPTY_SHA256_HEX
  assert hashed.sri() == EMPTY_SHA256_SRI
  assert hashed.render() == f'sha256:{EMPTY_SHA256_HEX}'


def test_guix_base32_parses_to_a_typed_hash() -> None:
  hashed = Hash.from_base32(GUIX_HELLO_SHA256)
  assert hashed.algorithm is HashAlgorithm.SHA256
  assert (
    hashed.hexdigest
    == '0d5f60154382fee10b114a1c34e785d8b1f492073ae2d3a6f7b147687b366aa0'
  )
  assert hashed.base32() == GUIX_HELLO_SHA256


def test_parse_accepts_all_three_renderings() -> None:
  hashed = sha256(b'')
  assert Hash.parse(EMPTY_SHA256_HEX) == hashed
  assert Hash.parse(f'sha256:{EMPTY_SHA256_HEX}') == hashed
  assert Hash.parse(EMPTY_SHA256_SRI) == hashed
  assert Hash.parse(hashed.base32()) == hashed


def test_parse_accepts_unpadded_sri_and_plain_base64() -> None:
  hashed = sha256(b'')
  assert Hash.parse(EMPTY_SHA256_SRI.rstrip('=')) == hashed
  assert Hash.from_sri(EMPTY_SHA256_SRI.rstrip('=')) == hashed
  assert Hash.parse('47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=') == hashed


def test_parse_accepts_sri_with_extra_padding() -> None:
  hashed = sha256(b'')
  assert Hash.parse(EMPTY_SHA256_SRI + '=') == hashed
  assert Hash.from_sri(EMPTY_SHA256_SRI + '=') == hashed


def test_sri_rejects_malformed_input() -> None:
  with pytest.raises(SodsError):
    Hash.from_sri('not-a-hash')
  with pytest.raises(SodsError):
    Hash.from_sri('sha256-!!!not-base64!!!')


def test_hash_length_is_checked() -> None:
  with pytest.raises(ValueError):
    Hash(HashAlgorithm.SHA256, b'short')


def test_algorithm_is_normalized_from_a_string() -> None:
  digest = sha256(b'').digest
  hashed = Hash(cast(HashAlgorithm, 'sha256'), digest)
  assert hashed.algorithm is HashAlgorithm.SHA256
  assert write_canonical(hashed).startswith(b'(hash "sha256" ')


@pytest.mark.parametrize('text', ['md5:00'])
def test_parse_rejects_unknown_algorithms(text: str) -> None:
  with pytest.raises(SodsError):
    Hash.parse(text)


def test_parse_accepts_sha512_with_an_algorithm_hint() -> None:
  expected = Hash(HashAlgorithm.SHA512, bytes(range(64)))
  sri = expected.sri()
  assert Hash.parse(sri) == expected
  assert Hash.parse(sri.split('-', 1)[1], algorithm='sha512') == expected
  assert Hash.parse(expected.hexdigest, algorithm='sha512') == expected


def test_parse_accepts_sha1_with_an_algorithm_hint() -> None:
  expected = Hash(HashAlgorithm.SHA1, bytes(range(20)))
  sri = expected.sri()
  assert Hash.parse(sri) == expected
  assert Hash.parse(sri.split('-', 1)[1], algorithm='sha1') == expected
  assert Hash.parse(expected.hexdigest, algorithm='sha1') == expected


def test_compress_folds_to_twenty_bytes() -> None:
  folded = compress(sha256(b'anything'), 20)
  assert len(folded) == 20
  zero = Hash(HashAlgorithm.SHA256, bytes(32))
  assert compress(zero, 20) == bytes(20)
