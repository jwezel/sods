'''Narinfo documents and Ed25519 signatures.'''

from __future__ import annotations

import base64
import binascii
from collections.abc import Iterable, Mapping

from sods.core.hashing import Hash
from sods.core.errors import SodsError
from sods.core.storepath import DEFAULT_STORE_DIR, StorePath
from sods.core.values import record
from sods.subst.ed25519 import PublicKey, SigningKey
from sods.subst.errors import NarInfoError, SignatureError


@record
class NarInfo:
  '''The metadata a binary cache publishes for one store path.'''

  store_path: StorePath
  url: str
  nar_hash: Hash
  nar_size: int
  references: tuple[StorePath, ...] = ()
  compression: str = 'none'
  file_hash: Hash | None = None
  file_size: int | None = None
  deriver: StorePath | None = None
  signatures: tuple[str, ...] = ()
  ca: str | None = None

  def fingerprint(self) -> bytes:
    '''Return the text Nix signs for this narinfo.'''
    references = ','.join(
      str(reference) for reference in sorted(self.references, key=str)
    )
    return (
      f'1;{self.store_path};{self.nar_hash.render()};{self.nar_size};{references}'
    ).encode()

  def sign(self, key_name: str, key: SigningKey) -> NarInfo:
    '''Return a copy with one more signature.'''
    signature = base64.b64encode(key.sign(self.fingerprint())).decode('ascii')
    return NarInfo(
      store_path=self.store_path,
      url=self.url,
      nar_hash=self.nar_hash,
      nar_size=self.nar_size,
      references=self.references,
      compression=self.compression,
      file_hash=self.file_hash,
      file_size=self.file_size,
      deriver=self.deriver,
      signatures=(*self.signatures, f'{key_name}:{signature}'),
      ca=self.ca,
    )

  def verify(self, keys: Mapping[str, PublicKey]) -> bool:
    '''Return whether any signature verifies against a trusted key.'''
    fingerprint = self.fingerprint()
    for signature in self.signatures:
      name, separator, encoded = signature.partition(':')
      if not separator:
        continue
      key = keys.get(name)
      if key is None:
        continue
      try:
        raw = base64.b64decode(encoded, validate=True)
      except (ValueError, binascii.Error):
        continue
      if key.verify(fingerprint, raw):
        return True
    return False

  def render(self) -> str:
    '''Serialise in the narinfo field order.'''
    lines = [
      f'StorePath: {self.store_path}',
      f'URL: {self.url}',
      f'Compression: {self.compression}',
    ]
    if self.file_hash is not None:
      lines.append(f'FileHash: {self.file_hash.render()}')
    if self.file_size is not None:
      lines.append(f'FileSize: {self.file_size}')
    lines.extend(
      [
        f'NarHash: {self.nar_hash.render()}',
        f'NarSize: {self.nar_size}',
        'References: ' + ' '.join(str(ref) for ref in self.references),
      ]
    )
    if self.deriver is not None:
      lines.append(f'Deriver: {self.deriver}')
    for signature in self.signatures:
      lines.append(f'Sig: {signature}')
    if self.ca is not None:
      lines.append(f'CA: {self.ca}')
    return '\n'.join(lines) + '\n'

  @classmethod
  def parse(cls, text: str, store_dir: str = DEFAULT_STORE_DIR) -> NarInfo:
    '''Parse a narinfo document, rejecting malformed required fields.'''
    fields: dict[str, list[str]] = {}
    for line in text.splitlines():
      if not line.strip():
        continue
      key, separator, value = line.partition(':')
      if not separator:
        raise NarInfoError(f'malformed narinfo line: {line!r}')
      fields.setdefault(key.strip(), []).append(value.strip())

    def required(name: str) -> str:
      values = fields.get(name)
      if not values:
        raise NarInfoError(f'missing narinfo field: {name}')
      return values[0]

    def optional(name: str) -> str | None:
      values = fields.get(name)
      return values[0] if values else None

    try:
      store_path = StorePath.parse(required('StorePath'), store_dir)
      nar_hash = Hash.parse(required('NarHash'))
      nar_size = int(required('NarSize'))
      references = tuple(
        StorePath.parse(reference, store_dir)
        for reference in required('References').split()
        if reference
      )
      file_hash_text = optional('FileHash')
      file_size_text = optional('FileSize')
      deriver_text = optional('Deriver')
      return cls(
        store_path=store_path,
        url=required('URL'),
        nar_hash=nar_hash,
        nar_size=nar_size,
        references=references,
        compression=optional('Compression') or 'none',
        file_hash=Hash.parse(file_hash_text) if file_hash_text else None,
        file_size=int(file_size_text) if file_size_text else None,
        deriver=StorePath.parse(deriver_text, store_dir) if deriver_text else None,
        signatures=tuple(fields.get('Sig', ())),
        ca=optional('CA'),
      )
    except (SodsError, ValueError, TypeError) as error:
      raise NarInfoError(f'invalid narinfo: {error}') from error


def parse_public_key(text: str) -> tuple[str, PublicKey]:
  '''Parse ``name:base64(public-key)``.'''
  name, separator, encoded = text.partition(':')
  if not separator or not name:
    raise SignatureError(f'not a public key: {text!r}')
  try:
    raw = base64.b64decode(encoded, validate=True)
  except ValueError as error:
    raise SignatureError(f'invalid public key encoding: {error}') from error
  return name, PublicKey(raw)


def public_keys(values: Iterable[str]) -> dict[str, PublicKey]:
  '''Parse a collection of public-key strings.'''
  return dict(parse_public_key(value) for value in values)
