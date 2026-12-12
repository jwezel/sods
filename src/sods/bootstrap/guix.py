'''The pinned Guix bootstrap binaries used as the SODS seed.

The tarballs and hashes are copied from Guix's ``gnu/packages/bootstrap.scm``
at ``GUIX_COMMIT``.  They are the prebuilt inputs Guix itself uses for the
initial ``gcc``/``binutils``/``glibc`` toolchain, so SODS does not need a
self-hosted hex0…hexN ladder.
'''

from __future__ import annotations

from typing import TYPE_CHECKING

from sods.bootstrap.errors import BootstrapError
from sods.core.hashing import Hash
from sods.core.values import record

if TYPE_CHECKING:
  from sods.pkgs.origin import Origin

GUIX_COMMIT = '9c91d4c7849d4436b08ac07b28ad185cbd53575c'
SYSTEM = 'x86_64-linux'
GUIX_BOOTSTRAP_EXECUTABLE_ID = '44f07d1dc6806e97c4e9ee3e6be883cc59dc666e'

# Guix's %bootstrap-base-urls, most reliable first.  The 2013 tarballs are
# still served by alpha.gnu.org; ftp.gnu.org has stopped carrying them.
GUIX_BOOTSTRAP_MIRRORS = (
  'https://alpha.gnu.org/gnu/guix/bootstrap',
  'https://ftpmirror.gnu.org/guix/bootstrap',
  'https://ftp.gnu.org/gnu/guix/bootstrap',
)

GUIX_BOOTSTRAP_EXECUTABLE_MIRRORS = (
  'https://git.savannah.gnu.org/cgit/guix.git/plain/gnu/packages/bootstrap',
  'https://ftpmirror.gnu.org/guix/bootstrap',
  'https://alpha.gnu.org/gnu/guix/bootstrap',
)


@record
class BootstrapSource:
  '''One pinned Guix bootstrap tarball.'''

  name: str
  version: str
  path: str
  sha256: str
  description: str = ''
  kind: str = 'tarball'

  def __post_init__(self) -> None:
    if not self.name:
      raise BootstrapError('a bootstrap source needs a name')
    if not self.path or self.path.startswith('/'):
      raise BootstrapError(f'{self.name}: invalid bootstrap path')
    try:
      self.hash()
    except ValueError as error:
      raise BootstrapError(f'{self.name}: invalid sha256: {error}') from error
    if self.kind not in {'tarball', 'executable'}:
      raise BootstrapError(f'{self.name}: unsupported kind {self.kind!r}')

  def hash(self) -> Hash:
    '''Return the pinned digest.'''
    return Hash.from_base32(self.sha256)

  def urls(self) -> tuple[str, ...]:
    '''Return the mirror URLs, in preference order.'''
    if self.kind == 'executable':
      return (
        f'https://codeberg.org/guix/guix/raw/commit/'
        f'{GUIX_BOOTSTRAP_EXECUTABLE_ID}/gnu/packages/bootstrap/'
        f'i686-linux/{self.path}',
        f'https://git.savannah.gnu.org/cgit/guix.git/plain/'
        f'gnu/packages/bootstrap/i686-linux/{self.path}'
        f'?id={GUIX_BOOTSTRAP_EXECUTABLE_ID}',
      )
    return tuple(f'{mirror}/{self.path}' for mirror in GUIX_BOOTSTRAP_MIRRORS)

  def origin(self) -> Origin:
    '''Return a flat fixed-output origin for the tarball.'''
    from sods.core.storepath import fixed_output_path
    from sods.pkgs.origin import Origin

    recursive = self.kind == 'executable'
    store_path = fixed_output_path(
      self.filename,
      self.hash(),
      recursive=recursive,
      store_dir='/gnu/store',
    )
    return Origin(
      name=self.name,
      sha256=self.hash(),
      urls=self.urls(),
      nar_urls=(f'https://bordeaux.guix.gnu.org/nar/lzip/{store_path.basename}',),
      recursive=recursive,
      executable=recursive,
    )

  @property
  def filename(self) -> str:
    '''Return the tarball's file name.'''
    return self.path.rsplit('/', 1)[-1]


GUIX_BOOTSTRAP_SOURCES = (
  BootstrapSource(
    name='bootstrap-binaries',
    version='20131110',
    path='x86_64-linux/20131110/static-binaries.tar.xz',
    sha256='0c533p9dhczzcsa1117gmfq3pc8w362g4mx84ik36srpr7cx2bg4',
    description='Static bash, coreutils, sed, grep, awk, tar, and xz',
  ),
  BootstrapSource(
    name='bootstrap-bash',
    version='20131110',
    path='bash',
    sha256='0rjaxyzjdllfkf1abczvgaf3cdcc7mmahyvdbkjmjzhgz92pv23g',
    kind='executable',
    description='Static bootstrap bash',
  ),
  BootstrapSource(
    name='bootstrap-mkdir',
    version='20131110',
    path='mkdir',
    sha256='133ybmfpkmsnysrzbngwvbysqnsmfi8is8zifs7i7n6n600h4s1w',
    kind='executable',
    description='Static bootstrap mkdir',
  ),
  BootstrapSource(
    name='bootstrap-tar',
    version='20131110',
    path='tar',
    sha256='07830bx29ad5i0l1ykj0g0b1jayjdblf01sr3ww9wbnwdbzinqms',
    kind='executable',
    description='Static bootstrap tar',
  ),
  BootstrapSource(
    name='bootstrap-xz',
    version='20131110',
    path='xz',
    sha256='0i9kxdi17bm5gxfi2xzm0y73p3ii0cqxli1sbljm6rh2fjgyn90k',
    kind='executable',
    description='Static bootstrap xz',
  ),
  BootstrapSource(
    name='bootstrap-linux-headers',
    version='4.14.67',
    path='i686-linux/20190815/'
    'linux-libre-headers-stripped-4.14.67-i686-linux.tar.xz',
    sha256='0sm2z9x4wk45bh6qfs94p0w1d6hsy6dqx9sw38qsqbvxwa1qzk8s',
    description='Linux-libre headers for the bootstrap toolchain',
  ),
  BootstrapSource(
    name='bootstrap-binutils',
    version='2.23.2',
    path='x86_64-linux/20131110/binutils-2.23.2.tar.xz',
    sha256='1j5yivz7zkjqfsfmxzrrrffwyayjqyfxgpi89df0w4qziqs2dg20',
    description='Bootstrap GNU Binutils',
  ),
  BootstrapSource(
    name='bootstrap-glibc',
    version='2.18',
    path='x86_64-linux/20131110/glibc-2.18.tar.xz',
    sha256='0jlqrgavvnplj1b083s20jj9iddr4lzfvwybw5xrcis9spbfzk7v',
    description='Bootstrap GNU C Library and headers',
  ),
  BootstrapSource(
    name='bootstrap-gcc',
    version='4.8.2',
    path='x86_64-linux/20131110/gcc-4.8.2.tar.xz',
    sha256='17ga4m6195n4fnbzdkmik834znkhs53nkypp6557pl1ps7dgqbls',
    description='Bootstrap GNU Compiler Collection',
  ),
)

_SOURCES = {source.name: source for source in GUIX_BOOTSTRAP_SOURCES}


def bootstrap_source(name: str) -> BootstrapSource:
  '''Return the pinned source called ``name``.'''
  try:
    return _SOURCES[name]
  except KeyError as error:
    raise BootstrapError(f'unknown bootstrap source: {name!r}') from error


def bootstrap_sources() -> tuple[BootstrapSource, ...]:
  '''Return all pinned sources in seed order.'''
  return GUIX_BOOTSTRAP_SOURCES
