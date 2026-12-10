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
  timeout: float = 3600.0,
) -> str:
  '''Build ``package`` with Guix and return its output store path.'''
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
  return paths[-1]


def guix_nar_hash(executable: str, path: str, *, timeout: float = 3600.0) -> Hash:
  '''Return the hash of Guix's export of ``path``.'''
  completed = _run(
    executable,
    ('archive', '--export', '--no-recursion', path),
    timeout=timeout,
  )
  return sha256(completed.stdout)


def compare(
  executable: str,
  package: str,
  sod_path: Path | str,
  *,
  system: str = 'x86_64-linux',
  build_timeout: float = 3600.0,
) -> C4Comparison:
  '''Compare ``sod_path`` with the Guix output for ``package``.'''
  path = Path(sod_path)
  if not path.exists():
    raise C4Error(f'SODS path does not exist: {path}')
  guix_path = guix_output_path(
    executable, package, system=system, timeout=build_timeout
  )
  guix_hash = guix_nar_hash(executable, guix_path, timeout=build_timeout)
  sod_hash = sha256(dump_path(path))
  return C4Comparison(
    package=package,
    sod_path=str(path),
    guix_path=guix_path,
    sod_hash=sod_hash,
    guix_hash=guix_hash,
  )
