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
  extra_ro_binds: tuple[tuple[Path, str], ...] = ()


@record
class BuildUser:
  '''An unprivileged identity used to run one build.'''

  name: str
  uid: int
  gid: int

  def __post_init__(self) -> None:
    if not self.name:
      raise SandboxError('build user needs a name')
    if self.uid <= 0 or self.gid <= 0:
      raise SandboxError('build users must not use the root uid or gid')

  @classmethod
  def parse(cls, spec: str) -> BuildUser:
    '''Parse ``NAME:UID:GID`` or ``UID:GID``.'''
    parts = spec.split(':')
    if len(parts) == 2:
      name, uid_text, gid_text = 'build', parts[0], parts[1]
    elif len(parts) == 3:
      name, uid_text, gid_text = parts
    else:
      raise SandboxError('build users are NAME:UID:GID or UID:GID')
    try:
      uid = int(uid_text)
      gid = int(gid_text)
    except ValueError as error:
      raise SandboxError(f'invalid build user: {spec!r}') from error
    return cls(name, uid, gid)


class Sandbox(Protocol):
  '''A build sandbox.'''

  def run(self, spec: SandboxSpec, log_path: Path) -> int: ...


def _umask_022() -> None:
  os.umask(0o022)


class BwrapSandbox:
  '''Bubblewrap sandbox with the host root or the store read-only.'''

  def __init__(
    self,
    executable: str = 'bwrap',
    build_user: BuildUser | None = None,
  ) -> None:
    self.executable = executable
    self.build_user = build_user

  def _prepare(self) -> None:
    _umask_022()
    user = self.build_user
    if user is not None:
      os.setgroups([user.gid])
      os.setgid(user.gid)
      os.setuid(user.uid)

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
    # Some upstream test suites write to the literal /tmp, not TMPDIR.  Give
    # every build a private writable /tmp so those tests work regardless of
    # where the store lives.
    command += ['--tmpfs', '/tmp']
    command += ['--ro-bind', spec.store_dir, spec.store_dir]
    if not spec.host_toolchain:
      shell = spec.env.get('SODS_SHELL')
      if shell:
        command += ['--dir', '/bin']
        command += ['--symlink', shell, '/bin/sh']
        command += ['--symlink', shell, '/bin/bash']
    for staging, final in spec.output_mounts:
      command += ['--bind', str(staging), str(final)]
    for source, target in spec.extra_ro_binds:
      command += ['--ro-bind', str(source), target]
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
          preexec_fn=self._prepare,
          check=False,
        )
    except subprocess.TimeoutExpired as error:
      raise SandboxError(f'build timed out after {spec.timeout}s') from error
    except (OSError, subprocess.SubprocessError) as error:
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
