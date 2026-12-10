'''``sods shell``: enter the environment of the current profile.'''

from __future__ import annotations

import argparse
import os
import subprocess
import sys

from sods.cli.environment import current_profile, profile_environment
from sods.core.errors import SodsError
from sods.store.layout import default_store_dir


def add_shell_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``shell`` command.'''
  shell = subparsers.add_parser('shell', help='enter the current profile environment')
  shell.add_argument('--store-dir', default=default_store_dir())
  shell.add_argument('--state-dir', default=None)
  shell.add_argument('--profile', default='default')
  shell.add_argument(
    '--command',
    dest='shell_command',
    default=None,
    metavar='CMD',
    help='run CMD with the profile environment instead of a shell',
  )


def run_shell_command(arguments: argparse.Namespace) -> int:
  '''Enter the profile environment, or run --command in it.'''
  try:
    profile = current_profile(arguments)
    env = profile_environment(profile)
    if arguments.shell_command is not None:
      completed = subprocess.run(
        ['/bin/sh', '-c', arguments.shell_command], env=env, check=False
      )
      return completed.returncode
    shell = os.environ.get('SHELL', '/bin/sh')
    os.execvpe(shell, [shell], env)
    return 0
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
