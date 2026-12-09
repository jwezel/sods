'''Peer credentials and authorization for the daemon socket.'''

from __future__ import annotations

import socket
import struct

from sods.core.values import record
from sods.daemon.errors import DaemonError

_SO_PEERCRED = getattr(socket, 'SO_PEERCRED', None)
# Linux's SO_PEERGROUPS; CPython does not expose the constant yet.
_SO_PEERGROUPS = 59 if _SO_PEERCRED is not None else None
_UCRED = struct.Struct('3i')
_GROUPS_BUFFER = 1024


@record
class PeerCredentials:
  '''The kernel-reported identity of a connected client.'''

  pid: int
  uid: int
  gid: int
  groups: frozenset[int] = frozenset()

  @property
  def gids(self) -> frozenset[int]:
    '''Return the primary and supplementary GIDs.'''
    return self.groups | {self.gid}


@record
class PeerPolicy:
  '''Which peers may use the daemon, and which may administer it.

  The daemon's own user is allowed unless ``allow_same_user`` is false.  Other
  clients must match an allowed UID or any of their GIDs.  GC requires an
  admin identity; same-user peers are admins by default.
  '''

  allow_same_user: bool = True
  allowed_uids: frozenset[int] = frozenset()
  allowed_gids: frozenset[int] = frozenset()
  admin_uids: frozenset[int] = frozenset()
  admin_gids: frozenset[int] = frozenset()

  def is_admin(self, credentials: PeerCredentials, daemon_uid: int) -> bool:
    '''Return whether the peer may run store-wide administration.'''
    if self.allow_same_user and credentials.uid == daemon_uid:
      return True
    return credentials.uid in self.admin_uids or not self.admin_gids.isdisjoint(
      credentials.gids
    )

  def allows(self, credentials: PeerCredentials, daemon_uid: int) -> bool:
    '''Return whether ``credentials`` may use a daemon owned by ``daemon_uid``.'''
    if self.allow_same_user and credentials.uid == daemon_uid:
      return True
    if self.is_admin(credentials, daemon_uid):
      return True
    return credentials.uid in self.allowed_uids or not self.allowed_gids.isdisjoint(
      credentials.gids
    )


def peer_credentials_supported() -> bool:
  '''Return whether this platform can report peer credentials.'''
  return _SO_PEERCRED is not None


def peer_credentials(connection: socket.socket) -> PeerCredentials:
  '''Read ``SO_PEERCRED`` (and supplementary groups) for a Unix socket.'''
  if _SO_PEERCRED is None:
    raise DaemonError('SO_PEERCRED is not available; the daemon is Linux-only')
  try:
    raw = connection.getsockopt(socket.SOL_SOCKET, _SO_PEERCRED, _UCRED.size)
    pid, uid, gid = _UCRED.unpack(raw)
  except (OSError, struct.error) as error:
    raise DaemonError(f'cannot read peer credentials: {error}') from error
  groups = {gid}
  if _SO_PEERGROUPS is not None:
    try:
      raw_groups = connection.getsockopt(
        socket.SOL_SOCKET, _SO_PEERGROUPS, _GROUPS_BUFFER
      )
      count = len(raw_groups) // 4
      groups.update(struct.unpack(f'{count}i', raw_groups[: count * 4]))
    except (OSError, struct.error):
      pass
  return PeerCredentials(pid=pid, uid=uid, gid=gid, groups=frozenset(groups))
