'''Profile environment helpers for ``sods shell`` and ``sods repl``.'''

from __future__ import annotations

import argparse
import os
from pathlib import Path

from sods.profile.errors import ProfileError
from sods.profile.profile import ProfileManager


def current_profile(arguments: argparse.Namespace) -> Path:
  '''Return the store path of the current generation of a profile.'''
  manager = ProfileManager(
    arguments.profile,
    state_dir=(Path(arguments.state_dir) if arguments.state_dir is not None else None),
    store_dir=arguments.store_dir,
  )
  current = manager.current()
  if current is None:
    raise ProfileError(f'profile {manager.name!r} has no current generation')
  return Path(current[2].path)


def profile_environment(
  profile: Path, *, base: dict[str, str] | None = None
) -> dict[str, str]:
  '''Build an environment that puts ``profile`` first on the search paths.'''
  profile = Path(profile)
  env = dict(os.environ if base is None else base)
  env['SODS_PROFILE'] = str(profile)
  env['PATH'] = _prepend(
    profile / 'bin',
    env.get('PATH', '/usr/local/bin:/usr/bin:/bin'),
  )
  env['XDG_DATA_DIRS'] = _prepend(
    profile / 'share',
    env.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share'),
  )
  env['MANPATH'] = _prepend(profile / 'share' / 'man', env.get('MANPATH', ''))
  env['LD_LIBRARY_PATH'] = _prepend(profile / 'lib', env.get('LD_LIBRARY_PATH', ''))
  return env


def _prepend(path: Path, existing: str) -> str:
  return str(path) + (os.pathsep + existing if existing else '')
