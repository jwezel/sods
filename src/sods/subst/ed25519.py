'''Pure-Python Ed25519 (RFC 8032) for narinfo signatures.

Nix uses Ed25519 over a textual fingerprint.  The standard library has no
Ed25519, so this module implements the reference algorithm.  It is not
constant-time and is intended for package-cache metadata, not secrets in a
hostile local process.
'''

from __future__ import annotations

import hashlib
from dataclasses import dataclass

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
I = pow(2, (P - 1) // 4, P)
_2D = (2 * D) % P


def _sha512(data: bytes) -> bytes:
  return hashlib.sha512(data).digest()


def _inv(value: int) -> int:
  return pow(value, P - 2, P)


def _recover_x(y: int, sign: int) -> int:
  x2 = (y * y - 1) * _inv(D * y * y + 1) % P
  x = pow(x2, (P + 3) // 8, P)
  if (x * x - x2) % P != 0:
    x = x * I % P
  if (x * x - x2) % P != 0:
    raise ValueError('invalid Ed25519 point')
  if x & 1 != sign:
    x = P - x
  return x


def _encode(point: tuple[int, int]) -> bytes:
  x, y = point
  return (y | ((x & 1) << 255)).to_bytes(32, 'little')


def _decode(data: bytes) -> tuple[int, int]:
  if len(data) != 32:
    raise ValueError('Ed25519 points are 32 bytes')
  y = int.from_bytes(data, 'little') & ((1 << 255) - 1)
  if y >= P:
    raise ValueError('non-canonical Ed25519 point encoding')
  sign = data[31] >> 7
  x = _recover_x(y, sign)
  if x % P == 0 and sign:
    raise ValueError('non-canonical Ed25519 point encoding')
  if (-x * x + y * y - 1 - D * x * x * y * y) % P != 0:
    raise ValueError('point is not on Ed25519')
  return (x, y)


# Extended coordinates: (X, Y, Z, T) with x=X/Z, y=Y/Z, T=XY/Z.
def _extended(point: tuple[int, int]) -> tuple[int, int, int, int]:
  x, y = point
  return (x, y, 1, x * y % P)


def _affine(point: tuple[int, int, int, int]) -> tuple[int, int]:
  x, y, z, _ = point
  iz = _inv(z)
  return (x * iz % P, y * iz % P)


_IDENTITY = (0, 1, 1, 0)


def _point_add(
  p1: tuple[int, int, int, int], p2: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
  x1, y1, z1, t1 = p1
  x2, y2, z2, t2 = p2
  a = (y1 - x1) * (y2 - x2) % P
  b = (y1 + x1) * (y2 + x2) % P
  c = t1 * _2D * t2 % P
  d = 2 * z1 * z2 % P
  e = (b - a) % P
  f = (d - c) % P
  g = (d + c) % P
  h = (b + a) % P
  return (e * f % P, g * h % P, f * g % P, e * h % P)


def _point_double(point: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
  x, y, z, _ = point
  a = x * x % P
  b = y * y % P
  c = 2 * z * z % P
  d = -a % P
  e = ((x + y) * (x + y) - a - b) % P
  g = (d + b) % P
  f = (g - c) % P
  h = (d - b) % P
  return (e * f % P, g * h % P, f * g % P, e * h % P)


def _scalar_multiply(
  scalar: int, point: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
  result = _IDENTITY
  addend = point
  while scalar:
    if scalar & 1:
      result = _point_add(result, addend)
    addend = _point_double(addend)
    scalar >>= 1
  return result


def _base_point() -> tuple[int, int]:
  y = 4 * _inv(5) % P
  x = _recover_x(y, 0)
  return (x, y)


_BASE = _extended(_base_point())


@dataclass(frozen=True)
class PublicKey:
  '''An Ed25519 public key.'''

  data: bytes

  def __post_init__(self) -> None:
    if len(self.data) != 32:
      raise ValueError('Ed25519 public keys are 32 bytes')

  def verify(self, message: bytes, signature: bytes) -> bool:
    '''Verify a detached signature.'''
    if len(signature) != 64:
      return False
    try:
      a = _decode(self.data)
      r = _decode(signature[:32])
    except ValueError:
      return False
    s = int.from_bytes(signature[32:], 'little')
    if s >= L:
      return False
    k = int.from_bytes(_sha512(signature[:32] + self.data + message), 'little') % L
    left = _scalar_multiply(s, _BASE)
    right = _point_add(_extended(r), _scalar_multiply(k, _extended(a)))
    return _encode(_affine(left)) == _encode(_affine(right))


@dataclass(frozen=True)
class SigningKey:
  '''An Ed25519 seed (32 bytes) and its public key.'''

  seed: bytes

  def __post_init__(self) -> None:
    if len(self.seed) != 32:
      raise ValueError('Ed25519 seeds are 32 bytes')

  @property
  def public_key(self) -> PublicKey:
    digest = _sha512(self.seed)
    scalar = _clamp(digest[:32])
    return PublicKey(_encode(_affine(_scalar_multiply(scalar, _BASE))))

  def sign(self, message: bytes) -> bytes:
    '''Sign ``message``, returning ``R || S``.'''
    digest = _sha512(self.seed)
    scalar = _clamp(digest[:32])
    prefix = digest[32:]
    public = self.public_key.data
    r = int.from_bytes(_sha512(prefix + message), 'little') % L
    encoded_r = _encode(_affine(_scalar_multiply(r, _BASE)))
    k = int.from_bytes(_sha512(encoded_r + public + message), 'little') % L
    s = (r + k * scalar) % L
    return encoded_r + s.to_bytes(32, 'little')


def _clamp(data: bytes) -> int:
  scalar = int.from_bytes(data, 'little')
  scalar &= (1 << 254) - 8
  scalar |= 1 << 254
  return scalar
