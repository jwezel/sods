'''Sandbox backends.

The M3 backend is bubblewrap.  A host-toolchain bridge (`impure_host_toolchain`)
provides the host root read-only; a pure derivation sees only its store inputs
and is expected to name a builder inside the store.
'''

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Protocol

from sods.core.storepath import StorePath
from sods.core.values import Map, record
from sods.engine.errors import SandboxError, UnsupportedSandbox


@record
class SandboxSpec:
  '''Everything a sandbox needs to run one build.'''

  build_dir: Path
  store_dir: str
  host_toolchain: bool
  output_mounts: tuple[tuple[Path, StorePath], ...]
  env: Map[str, str]
  builder: str
  args: tuple[str, ...]
  timeout: int | None
  work_dir: str = '/mnt'


class Sandbox(Protocol):
  '''A build sandbox.'''

  def run(self, spec: SandboxSpec, log_path: Path) -> int: ...


def _umask_022() -> None:
  os.umask(0o022)


class BwrapSandbox:
  '''Bubblewrap sandbox with the host root or the store read-only.'''

  def __init__(self, executable: str = 'bwrap') -> None:
    self.executable = executable

  def available(self) -> bool:
    '''Return whether the bubblewrap executable exists.'''
    return shutil.which(self.executable) is not None

  def command(self, spec: SandboxSpec) -> list[str]:
    '''Build the bubblewrap command line for ``spec``.'''
    command = [
      self.executable,
      '--unshare-all',
      '--die-with-parent',
      '--new-session',
    ]
    if spec.host_toolchain:
      # A selective host root: the toolchain lives in /usr, but /home, /root,
      # /var, and the host /tmp stay invisible.
      command += ['--ro-bind', '/usr', '/usr']
      for link, target in (
        ('/bin', '/usr/bin'),
        ('/sbin', '/usr/sbin'),
        ('/lib', '/usr/lib'),
        ('/lib64', '/usr/lib64'),
      ):
        if Path(target).exists():
          command += ['--symlink', target, link]
        elif Path(link).exists():
          command += ['--ro-bind', link, link]
      if Path('/etc').exists():
        command += ['--ro-bind', '/etc', '/etc']
    for parent in _parent_directories(spec.store_dir):
      command += ['--dir', parent]
    command += ['--dir', spec.work_dir]
    command += [
      '--bind',
      str(spec.build_dir),
      spec.work_dir,
      '--chdir',
      spec.work_dir,
    ]
    command += ['--ro-bind', spec.store_dir, spec.store_dir]
    for staging, final in spec.output_mounts:
      command += ['--bind', str(staging), str(final)]
    command += ['--proc', '/proc', '--dev', '/dev', '--clearenv']
    for key, value in sorted(spec.env.items()):
      command += ['--setenv', key, value]
    command += ['--', spec.builder, *spec.args]
    return command

  def run(self, spec: SandboxSpec, log_path: Path) -> int:
    '''Run the build, writing stdout and stderr to ``log_path``.'''
    if not self.available():
      raise SandboxError(
        f'{self.executable} is not installed; install bubblewrap to build'
      )
    command = self.command(spec)
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    try:
      with log_path.open('wb') as log:
        completed = subprocess.run(
          command,
          stdout=log,
          stderr=subprocess.STDOUT,
          env={},
          timeout=spec.timeout,
          preexec_fn=_umask_022,
          check=False,
        )
    except subprocess.TimeoutExpired as error:
      raise SandboxError(f'build timed out after {spec.timeout}s') from error
    except OSError as error:
      raise SandboxError(f'cannot run sandbox: {error}') from error
    return completed.returncode


class NullSandbox:
  '''Explicitly unsupported no-op sandbox.'''

  def available(self) -> bool:
    '''Return false; the null sandbox is not implemented.'''
    return False

  def run(self, spec: SandboxSpec, log_path: Path) -> int:
    '''Refuse to run without a sandbox.'''
    raise UnsupportedSandbox('the null sandbox is not implemented; use BwrapSandbox')


def host_path(spec: SandboxSpec) -> Sequence[str]:
  '''Return the PATH entries visible to a host-toolchain build.'''
  if not spec.host_toolchain:
    return ()
  return ('/usr/local/bin', '/usr/bin', '/bin')


def _parent_directories(path: str) -> list[str]:
  '''Return the parent directories of an absolute path, outermost first.'''
  parents: list[str] = []
  parent = PurePosixPath(path).parent
  while str(parent) != '/':
    parents.append(str(parent))
    parent = parent.parent
  return list(reversed(parents))
