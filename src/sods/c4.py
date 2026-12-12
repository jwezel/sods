'''C4 comparison: a SODS store path against the same Guix output.

Actual measurements require a working Guix installation.  This module only
implements the comparison; the CLI reports a clear error when ``guix`` is not
installed.
'''

from __future__ import annotations

import subprocess
from pathlib import Path

from sods.core.errors import SodsError
from sods.core.hashing import Hash, sha256
from sods.core.values import record
from sods.store.nar import dump_path


class C4Error(SodsError):
  '''A C4 comparison could not be performed.'''


@record
class C4Comparison:
  '''The SODS and Guix NAR hashes for one package output.'''

  package: str
  output: str
  sod_path: str
  guix_path: str
  sod_hash: Hash
  guix_hash: Hash

  @property
  def equal(self) -> bool:
    '''Return whether the two NAR hashes match.'''
    return self.sod_hash == self.guix_hash


def _run(
  executable: str,
  arguments: tuple[str, ...],
  *,
  timeout: float,
) -> subprocess.CompletedProcess[bytes]:
  command = [executable, *arguments]
  try:
    return subprocess.run(
      command,
      capture_output=True,
      check=True,
      timeout=timeout,
    )
  except FileNotFoundError as error:
    raise C4Error(f'guix is not installed: {executable}') from error
  except subprocess.TimeoutExpired as error:
    raise C4Error(f'guix timed out: {" ".join(command)}') from error
  except subprocess.CalledProcessError as error:
    detail = error.stderr.decode('utf-8', 'replace').strip()
    raise C4Error(
      f'guix failed ({error.returncode}): {detail or " ".join(command)}'
    ) from error


def guix_output_path(
  executable: str,
  package: str,
  *,
  system: str = 'x86_64-linux',
  output: str = 'out',
  timeout: float = 3600.0,
) -> str:
  '''Build ``package`` with Guix and return the ``output`` store path.'''
  completed = _run(
    executable,
    ('build', '--no-grafts', f'--system={system}', package),
    timeout=timeout,
  )
  paths = [
    line.strip()
    for line in completed.stdout.decode('utf-8', 'replace').splitlines()
    if line.strip().startswith('/')
  ]
  if not paths:
    raise C4Error(f'guix build produced no store path for {package}')
  # ``guix build`` prints every output, and the declaration order is not
  # guaranteed (make prints its ``debug`` output first).  The primary output
  # has the shortest basename: ``<hash>-<name>-<version>``; other outputs add
  # a suffix such as ``-static`` or ``-debug``.
  if output == 'out':
    return min(paths, key=lambda path: (len(path.rsplit('/', 1)[-1]), path))
  suffix = f'-{output}'
  for path in paths:
    if path.rsplit('/', 1)[-1].endswith(suffix):
      return path
  raise C4Error(f'guix build produced no {output!r} output for {package}')


def guix_nar_hash(executable: str, path: str, *, timeout: float = 3600.0) -> Hash:
  '''Return Guix's recursive NAR hash of ``path``.

  ``guix hash -r`` serializes the directory as a NAR and hashes it, which is
  the same value SODS computes with ``dump_path``.  Earlier versions of this
  harness hashed ``guix archive --export`` instead, but that stream carries an
  eight-byte count and a trailing signature, so hashing it never matched the
  NAR.
  '''
  completed = _run(
    executable,
    ('hash', '-r', '--format=nix-base32', path),
    timeout=timeout,
  )
  lines = [
    line.strip()
    for line in completed.stdout.decode('utf-8', 'replace').splitlines()
    if line.strip()
  ]
  if not lines:
    raise C4Error(f'guix hash produced no hash for {path}')
  return Hash.from_base32(lines[-1])


def compare(
  executable: str,
  package: str,
  sod_path: Path | str,
  *,
  system: str = 'x86_64-linux',
  output: str = 'out',
  build_timeout: float = 3600.0,
) -> C4Comparison:
  '''Compare ``sod_path`` with Guix's ``output`` for ``package``.'''
  path = Path(sod_path)
  if not path.exists():
    raise C4Error(f'SODS path does not exist: {path}')
  guix_path = guix_output_path(
    executable, package, system=system, output=output, timeout=build_timeout
  )
  guix_hash = guix_nar_hash(executable, guix_path, timeout=build_timeout)
  sod_hash = sha256(dump_path(path))
  return C4Comparison(
    package=package,
    output=output,
    sod_path=str(path),
    guix_path=guix_path,
    sod_hash=sod_hash,
    guix_hash=guix_hash,
  )
