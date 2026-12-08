'''Build-engine errors.'''

from __future__ import annotations

from sods.core.errors import SodsError


class BuildError(SodsError):
  '''A build failed or could not be scheduled.'''


class SandboxError(BuildError):
  '''The sandbox could not be created or run.'''


class UnsupportedSandbox(SandboxError):
  '''The requested sandbox backend is not implemented.'''
