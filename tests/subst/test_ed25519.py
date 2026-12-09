from __future__ import annotations

from sods.subst.ed25519 import PublicKey, SigningKey

SEED = bytes.fromhex('9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60')
PUBLIC = bytes.fromhex(
  'd75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a'
)
SIGNATURE = bytes.fromhex(
  'e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155'
  '5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b'
)


def test_rfc_8032_vector() -> None:
  key = SigningKey(SEED)
  assert key.public_key.data == PUBLIC
  assert key.sign(b'') == SIGNATURE
  assert PublicKey(PUBLIC).verify(b'', SIGNATURE)


def test_verify_rejects_tampering() -> None:
  public = PublicKey(PUBLIC)
  assert not public.verify(b'x', SIGNATURE)
  tampered = bytearray(SIGNATURE)
  tampered[0] ^= 1
  assert not public.verify(b'', bytes(tampered))
  assert not public.verify(b'', SIGNATURE[:32])


def test_key_lengths_are_checked() -> None:
  import pytest

  with pytest.raises(ValueError):
    SigningKey(b'short')
  with pytest.raises(ValueError):
    PublicKey(b'short')


def test_non_canonical_encodings_are_rejected() -> None:
  import pytest

  from sods.subst.ed25519 import _decode

  with pytest.raises(ValueError, match='non-canonical'):
    _decode(b'\xff' * 32)
  identity_with_sign = (1 | (1 << 255)).to_bytes(32, 'little')
  with pytest.raises(ValueError, match='non-canonical'):
    _decode(identity_with_sign)
  assert not PublicKey(b'\xff' * 32).verify(b'', SIGNATURE)
