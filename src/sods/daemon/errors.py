'''Daemon errors shared by the server, client, and protocol.'''

from __future__ import annotations

from sods.core.errors import SodsError


class DaemonError(SodsError):
  '''The daemon rejected a request or could not be reached.'''
