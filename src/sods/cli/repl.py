'''``sods repl``: a Python REPL with the profile environment.'''

from __future__ import annotations

import argparse
import code
import os
import subprocess
import sys

from sods.cli.environment import current_profile, profile_environment
from sods.core.errors import SodsError
from sods.store.layout import default_store_dir


def add_repl_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``repl`` command.'''
  repl = subparsers.add_parser('repl', help='start a Python REPL for SODS')
  repl.add_argument('--store-dir', default=default_store_dir())
  repl.add_argument('--state-dir', default=None)
  repl.add_argument('--profile', default='default')
  repl.add_argument(
    '--command',
    dest='repl_command',
    default=None,
    metavar='CODE',
    help='run CODE with the profile environment instead of a REPL',
  )


def run_repl_command(arguments: argparse.Namespace) -> int:
  '''Start a REPL, or run --command in the profile environment.'''
  try:
    profile = current_profile(arguments)
    env = profile_environment(profile)
    if arguments.repl_command is not None:
      completed = subprocess.run(
        [sys.executable, '-c', arguments.repl_command], env=env, check=False
      )
      return completed.returncode
    os.environ.update(env)
    import sods
    from sods.pkgs import PACKAGES, package_by_name

    code.interact(
      banner=f'SODS repl: profile {profile}',
      local={
        'sods': sods,
        'PACKAGES': PACKAGES,
        'package_by_name': package_by_name,
      },
    )
    return 0
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
