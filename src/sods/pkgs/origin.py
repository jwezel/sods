'''Source origins as pure values.

Fetching and verifying a source is an effect and lives in ``sods.lang.plan``.
The value can compute its store path without touching the network.
'''

from __future__ import annotations

from pathlib import Path

from sods.core.hashing import Hash
from sods.core.storepath import (
  DEFAULT_STORE_DIR,
  StorePath,
  fixed_output_path,
  valid_name,
)
from sods.core.values import record
from sods.pkgs.errors import OriginError

_METHODS = frozenset({'url-fetch', 'git-fetch', 'local'})


@record
class Origin:
  '''A fixed-output source description.'''

  name: str
  sha256: Hash
  url: str | None = None
  method: str = 'url-fetch'
  recursive: bool = False
  directory: bool = False
  commit: str | None = None
  path: Path | str | None = None
  urls: tuple[str, ...] = ()
  nar_urls: tuple[str, ...] = ()
  executable: bool = False
  submodules: bool = False

  def __post_init__(self) -> None:
    if not valid_name(self.name):
      raise OriginError(f'invalid origin name: {self.name!r}')
    if self.method not in _METHODS:
      raise OriginError(f'unknown origin method: {self.method!r}')
    if self.method == 'local':
      if self.path is None:
        raise OriginError('local origins need a path')
    else:
      if not self.urls and self.url is None:
        raise OriginError(f'{self.method} origins need a URL')
    if self.method == 'git-fetch' and not self.recursive:
      raise OriginError('git-fetch origins are recursive')
    if self.directory and not self.recursive:
      raise OriginError('directory sources must be recursive')
    if self.submodules and self.method != 'git-fetch':
      raise OriginError('only git-fetch origins can fetch submodules')

  def endpoints(self) -> tuple[str, ...]:
    '''Return the candidate URLs, in preference order.'''
    if self.urls:
      return self.urls if self.url is None else (self.url, *self.urls)
    return () if self.url is None else (self.url,)

  def store_path(self, store_dir: str = DEFAULT_STORE_DIR) -> StorePath:
    '''Return the fixed-output store path for this origin.'''
    return fixed_output_path(
      self.name,
      self.sha256,
      recursive=self.recursive,
      store_dir=store_dir,
    )


def origin(
  name: str,
  sha256: Hash | str,
  *,
  url: str | None = None,
  method: str = 'url-fetch',
  recursive: bool = False,
  directory: bool = False,
  commit: str | None = None,
  path: Path | str | None = None,
  urls: tuple[str, ...] = (),
  nar_urls: tuple[str, ...] = (),
  executable: bool = False,
  submodules: bool = False,
) -> Origin:
  '''Build an origin from a base32 hash or a ``Hash`` value.'''
  hashed = Hash.from_base32(sha256) if isinstance(sha256, str) else sha256
  return Origin(
    name=name,
    sha256=hashed,
    url=url,
    method=method,
    recursive=recursive,
    directory=directory,
    commit=commit,
    path=path,
    urls=urls,
    nar_urls=nar_urls,
    executable=executable,
    submodules=submodules,
  )
