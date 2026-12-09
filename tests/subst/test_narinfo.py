from __future__ import annotations

import base64

import pytest

from sods.core.hashing import sha256
from sods.core.storepath import StorePath
from sods.subst.ed25519 import SigningKey
from sods.subst.errors import NarInfoError
from sods.subst.narinfo import NarInfo, parse_public_key

STORE = '/sods/store'
NAR_HASH = sha256(b'nar bytes')


def narinfo() -> NarInfo:
  return NarInfo(
    store_path=StorePath('0' * 32, 'demo', STORE),
    url='nar/demo.nar',
    nar_hash=NAR_HASH,
    nar_size=9,
    references=(StorePath('1' * 32, 'dep', STORE),),
    compression='none',
    file_hash=NAR_HASH,
    file_size=9,
    deriver=StorePath('2' * 32, 'demo.drv', STORE),
  )


def test_render_and_parse_round_trip() -> None:
  original = narinfo()
  restored = NarInfo.parse(original.render(), STORE)
  assert restored == original
  assert b'1;/sods/store/000' in original.fingerprint()


def test_signature_round_trip() -> None:
  key = SigningKey(b'\x01' * 32)
  signed = narinfo().sign('test-key', key)
  assert signed.verify({'test-key': key.public_key})
  assert not signed.verify({'other-key': key.public_key})
  parsed = NarInfo.parse(signed.render(), STORE)
  assert parsed.verify({'test-key': key.public_key})


def test_tampering_invalidates_the_signature() -> None:
  key = SigningKey(b'\x02' * 32)
  signed = narinfo().sign('test-key', key)
  tampered = NarInfo(
    store_path=signed.store_path,
    url=signed.url,
    nar_hash=sha256(b'other'),
    nar_size=signed.nar_size,
    references=signed.references,
    compression=signed.compression,
    file_hash=signed.file_hash,
    file_size=signed.file_size,
    deriver=signed.deriver,
    signatures=signed.signatures,
  )
  assert not tampered.verify({'test-key': key.public_key})


def test_parse_rejects_missing_fields() -> None:
  with pytest.raises(NarInfoError):
    NarInfo.parse(
      'StorePath: /sods/store/00000000000000000000000000000000-demo\n', STORE
    )
  with pytest.raises(NarInfoError):
    NarInfo.parse('not a field\n', STORE)


def test_public_key_parsing() -> None:
  key = SigningKey(b'\x03' * 32)
  encoded = base64.b64encode(key.public_key.data).decode('ascii')
  name, parsed = parse_public_key(f'test:{encoded}')
  assert name == 'test'
  assert parsed == key.public_key
  with pytest.raises(Exception):
    parse_public_key('not-a-key')
