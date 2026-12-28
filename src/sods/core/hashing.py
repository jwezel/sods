'''Hash values with the renderings Nix and Guix use.'''

from __future__ import annotations

import base64
import binascii
import hashlib
from dataclasses import dataclass
from enum import StrEnum

from sods.core import base32
from sods.core.errors import Base32Error, SodsError


class HashAlgorithm(StrEnum):
  '''Hash algorithms supported by the store.'''

  SHA1 = 'sha1'
  SHA256 = 'sha256'
  SHA512 = 'sha512'


_DIGEST_LENGTHS: dict[HashAlgorithm, int] = {
  HashAlgorithm.SHA1: 20,
  HashAlgorithm.SHA256: 32,
  HashAlgorithm.SHA512: 64,
}


def _coerce_algorithm(algorithm: HashAlgorithm | str) -> HashAlgorithm:
  '''Return ``algorithm`` as an enum, or raise ``SodsError``.'''
  try:
    return HashAlgorithm(algorithm)
  except ValueError as error:
    raise SodsError(f'unsupported hash algorithm: {algorithm!r}') from error


@dataclass(frozen=True, slots=True)
class Hash:
  '''A typed digest.

  A hash is a value: two hashes with the same algorithm and digest are equal,
  and neither can be mutated.
  '''

  algorithm: HashAlgorithm
  digest: bytes

  def __post_init__(self) -> None:
    algorithm = _coerce_algorithm(self.algorithm)
    object.__setattr__(self, 'algorithm', algorithm)
    expected = _DIGEST_LENGTHS[algorithm]
    if len(self.digest) != expected:
      raise ValueError(
        f'{algorithm} digests are {expected} bytes, got {len(self.digest)}'
      )

  @property
  def hexdigest(self) -> str:
    return self.digest.hex()

  def base32(self) -> str:
    '''Return the digest in Nix base32, as printed in Guix package sources.'''
    return base32.encode(self.digest)

  def sri(self) -> str:
    '''Return the digest in Subresource Integrity form, ``sha256-<base64>``.'''
    encoded = base64.b64encode(self.digest).decode('ascii')
    return f'{self.algorithm}-{encoded}'

  def render(self, *, include_type: bool = True) -> str:
    '''Render the hash as ``sha256:<hex>``, the form used in store-path types.'''
    if include_type:
      return f'{self.algorithm}:{self.hexdigest}'
    return self.hexdigest

  def __str__(self) -> str:
    return self.render()

  @classmethod
  def from_hex(cls, text: str, algorithm: HashAlgorithm = HashAlgorithm.SHA256) -> Hash:
    return cls(_coerce_algorithm(algorithm), bytes.fromhex(text))

  @classmethod
  def from_base32(
    cls, text: str, algorithm: HashAlgorithm = HashAlgorithm.SHA256
  ) -> Hash:
    normalized = _coerce_algorithm(algorithm)
    length = _DIGEST_LENGTHS[normalized]
    return cls(normalized, base32.decode_exact(text, length))

  @classmethod
  def from_base64(
    cls, text: str, algorithm: HashAlgorithm = HashAlgorithm.SHA256
  ) -> Hash:
    '''Parse standard base64, padded or unpadded, as Nix accepts hashes.

    Nix tolerates SRI hashes with redundant trailing padding (some Nixpkgs
    recipes carry an extra ``=``), so normalize the padding before decoding.
    '''
    stripped = text.rstrip('=')
    padded = stripped + '=' * (-len(stripped) % 4)
    try:
      digest = base64.b64decode(padded, validate=True)
    except (ValueError, binascii.Error) as error:
      raise SodsError(f'invalid base64 in hash: {text!r}') from error
    return cls(_coerce_algorithm(algorithm), digest)

  @classmethod
  def from_sri(cls, text: str) -> Hash:
    '''Parse an SRI hash; Nix emits the base64 digest without padding.'''
    algorithm_name, separator, encoded = text.partition('-')
    if not separator:
      raise SodsError(f'not an SRI hash: {text!r}')
    algorithm = _coerce_algorithm(algorithm_name)
    return cls.from_base64(encoded, algorithm)

  @classmethod
  def parse(
    cls, text: str, algorithm: HashAlgorithm | str | None = None
  ) -> Hash:
    '''Parse hex, base64, base32, or SRI, with or without an algorithm prefix.'''
    known_algorithms = {item.value for item in HashAlgorithm}
    if '-' in text and text.split('-', 1)[0] in known_algorithms:
      return cls.from_sri(text)
    selected = (
      _coerce_algorithm(algorithm) if algorithm is not None else HashAlgorithm.SHA256
    )
    if ':' in text:
      algorithm_name, _, text = text.partition(':')
      selected = _coerce_algorithm(algorithm_name)
    hex_length = _DIGEST_LENGTHS[selected] * 2
    if len(text) == hex_length and all(
      character in '0123456789abcdef' for character in text.lower()
    ):
      return cls.from_hex(text, selected)
    try:
      return cls.from_base32(text, selected)
    except Base32Error:
      return cls.from_base64(text, selected)


def hash_data(
  data: bytes, algorithm: HashAlgorithm | str = HashAlgorithm.SHA256
) -> Hash:
  '''Hash bytes with ``algorithm``.'''
  normalized = _coerce_algorithm(algorithm)
  return Hash(normalized, hashlib.new(normalized.value, data).digest())


def sha256(data: bytes) -> Hash:
  '''Hash bytes with SHA-256.'''
  return hash_data(data, HashAlgorithm.SHA256)


def compress(hash_: Hash, size: int = 20) -> bytes:
  '''Fold a digest into ``size`` bytes, as Nix does for store-path hash parts.'''
  if size <= 0:
    raise ValueError('compressed size must be positive')
  folded = bytearray(size)
  for index, byte in enumerate(hash_.digest):
    folded[index % size] ^= byte
  return bytes(folded)
