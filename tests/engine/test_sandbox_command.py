'''The sandbox gives pure builds a seeded /bin/sh.'''

from __future__ import annotations

from pathlib import Path

from sods.core.values import Map
from sods.engine.sandbox import BwrapSandbox, SandboxSpec


def _spec(host_toolchain: bool) -> SandboxSpec:
  shell = '/sods/store/hash-bootstrap-binaries/bin/bash'
  return SandboxSpec(
    build_dir=Path('/tmp/build'),
    store_dir='/sods/store',
    host_toolchain=host_toolchain,
    output_mounts=(),
    env=Map.of(SODS_SHELL=shell),
    builder=shell,
    args=('-c', 'true'),
    timeout=None,
  )


def test_pure_sandbox_links_sh_to_the_seeded_shell() -> None:
  command = BwrapSandbox('/usr/bin/bwrap').command(_spec(False))
  shell = '/sods/store/hash-bootstrap-binaries/bin/bash'
  assert '--dir' in command
  assert '/bin' in command
  pairs = [
    (command[index + 1], command[index + 2])
    for index, item in enumerate(command)
    if item == '--symlink'
  ]
  assert (shell, '/bin/sh') in pairs
  assert (shell, '/bin/bash') in pairs


def test_host_sandbox_does_not_link_the_seeded_shell() -> None:
  command = BwrapSandbox('/usr/bin/bwrap').command(_spec(True))
  shell = '/sods/store/hash-bootstrap-binaries/bin/bash'
  pairs = [
    (command[index + 1], command[index + 2])
    for index, item in enumerate(command)
    if item == '--symlink'
  ]
  assert (shell, '/bin/sh') not in pairs
