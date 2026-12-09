'''Peer credentials and authorization for the daemon socket.'''

from __future__ import annotations

import socket
import struct

from sods.core.values import record
from sods.daemon.errors import DaemonError

_SO_PEERCRED = getattr(socket, 'SO_PEERCRED', 17)
_UCRED = struct.Struct('3i')


@record
class PeerCredentials:
  '''The kernel-reported identity of a connected client.'''

  pid: int
  uid: int
  gid: int


@record
class PeerPolicy:
  '''Which peers may use the daemon.

  The daemon's own user is allowed unless ``allow_same_user`` is false.  Other
  clients must match an allowed UID or primary GID.
  '''

  allow_same_user: bool = True
  allowed_uids: frozenset[int] = frozenset()
  allowed_gids: frozenset[int] = frozenset()

  def allows(self, credentials: PeerCredentials, daemon_uid: int) -> bool:
    '''Return whether ``credentials`` may use a daemon owned by ``daemon_uid``.'''
    if self.allow_same_user and credentials.uid == daemon_uid:
      return True
    return credentials.uid in self.allowed_uids or credentials.gid in self.allowed_gids


def peer_credentials(connection: socket.socket) -> PeerCredentials:
  '''Read ``SO_PEERCRED`` for a connected Unix socket.'''
  try:
    raw = connection.getsockopt(socket.SOL_SOCKET, _SO_PEERCRED, _UCRED.size)
    pid, uid, gid = _UCRED.unpack(raw)
  except (AttributeError, OSError, struct.error) as error:
    raise DaemonError(f'cannot read peer credentials: {error}') from error
  return PeerCredentials(pid=pid, uid=uid, gid=gid)
