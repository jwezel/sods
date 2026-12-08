from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sods.core import base32
from sods.core.errors import Base32Error

GUIX_HELLO_SHA256 = '183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd'
GUIX_HELLO_HEX = '0d5f60154382fee10b114a1c34e785d8b1f492073ae2d3a6f7b147687b366aa0'


def test_guix_hash_decodes_to_the_declared_sha256() -> None:
  decoded = base32.decode_exact(GUIX_HELLO_SHA256, 32)
  assert decoded.hex() == GUIX_HELLO_HEX


def test_guix_hash_round_trips() -> None:
  decoded = base32.decode_exact(GUIX_HELLO_SHA256, 32)
  assert base32.encode(decoded) == GUIX_HELLO_SHA256


@pytest.mark.parametrize(
  ('data', 'encoded'),
  [
    (b'', ''),
    (b'\x00', '00'),
    (b'\x00\x00', '0000'),
    (b'\xff', '7z'),
  ],
)
def test_known_vectors(data: bytes, encoded: str) -> None:
  assert base32.encode(data) == encoded
  assert base32.decode(encoded) == data


@given(st.binary(max_size=64))
def test_round_trip(data: bytes) -> None:
  assert base32.decode(base32.encode(data)) == data


def test_invalid_character_is_rejected() -> None:
  with pytest.raises(Base32Error):
    base32.decode('e' * 52)


def test_non_canonical_trailing_bits_are_rejected() -> None:
  assert base32.encode(b'\x00') == '00'
  with pytest.raises(Base32Error):
    base32.decode('80')


@pytest.mark.parametrize('text', ['0', '001', '000000'])
def test_non_canonical_lengths_are_rejected(text: str) -> None:
  with pytest.raises(Base32Error):
    base32.decode(text)


def test_five_characters_decode_to_three_bytes() -> None:
  assert base32.decode('00000') == b'\x00\x00\x00'


def test_decode_exact_checks_the_length() -> None:
  with pytest.raises(Base32Error):
    base32.decode_exact('00', 32)
  assert base32.decode_exact('', 0) == b''
