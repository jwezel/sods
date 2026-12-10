'''A DaemonStore over a subprocess's stdio, e.g. ``ssh host sods builder``.'''

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence

from sods.core.storepath import StorePath
from sods.daemon.client import _UPLOAD_OPERATIONS, DaemonStore
from sods.daemon.errors import DaemonError


class CommandStore(DaemonStore):
  '''Speak the builder protocol to a long-lived child process.'''

  def __init__(
    self,
    command: Sequence[str],
    *,
    timeout: float = 30.0,
    operation_timeout: float = 600.0,
    build_timeout: float = 3600.0,
  ) -> None:
    self.command = list(command)
    self.timeout = timeout
    self.operation_timeout = operation_timeout
    self.build_timeout = build_timeout
    self._max_upload_bytes: int | None = None
    try:
      self._process = subprocess.Popen(
        self.command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
      )
    except OSError as error:
      raise DaemonError(f'cannot start builder: {error}') from error
    try:
      self.store_dir = str(self._call('store_dir'))
    except BaseException:
      self.close()
      raise

  def _request(
    self, operation: str, payload: dict[str, object], body: bytes = b''
  ) -> object:
    request = {'op': operation, **payload}
    if operation in _UPLOAD_OPERATIONS:
      request['size'] = len(body)
    stdin = self._process.stdin
    assert stdin is not None
    try:
      stdin.write(json.dumps(request).encode('utf-8') + b'\n')
      if body:
        stdin.write(body)
      stdin.flush()
    except OSError as error:
      raise DaemonError(f'builder write failed: {error}') from error
    return self._read_response()

  def _read_response(self) -> object:
    stdout = self._process.stdout
    assert stdout is not None
    try:
      line = stdout.readline()
    except OSError as error:
      raise DaemonError(f'builder read failed: {error}') from error
    if not line:
      raise DaemonError('builder closed the connection')
    try:
      response = json.loads(line.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
      raise DaemonError(f'invalid builder response: {error}') from error
    if not isinstance(response, dict):
      raise DaemonError('invalid builder response')
    if not response.get('ok'):
      raise DaemonError(str(response.get('error', 'builder error')))
    return response.get('value')

  def export_nar(self, path: StorePath) -> bytes:
    stdin = self._process.stdin
    assert stdin is not None
    try:
      stdin.write(
        json.dumps({'op': 'export_nar', 'path': str(path)}).encode('utf-8') + b'\n'
      )
      stdin.flush()
    except OSError as error:
      raise DaemonError(f'builder write failed: {error}') from error
    value = self._read_response()
    if not isinstance(value, dict):
      raise DaemonError('invalid NAR export response')
    try:
      size = int(str(value['size']))
    except (KeyError, TypeError, ValueError) as error:
      raise DaemonError(f'invalid NAR export size: {error}') from error
    stdout = self._process.stdout
    assert stdout is not None
    body = bytearray()
    while len(body) < size:
      chunk = stdout.read(size - len(body))
      if not chunk:
        raise DaemonError('truncated NAR export')
      body.extend(chunk)
    return bytes(body)

  def close(self) -> None:
    process = getattr(self, '_process', None)
    if process is None or process.poll() is not None:
      return
    if process.stdin is not None:
      try:
        process.stdin.close()
      except OSError:
        pass
    try:
      process.wait(timeout=5)
    except subprocess.TimeoutExpired:
      process.kill()
      process.wait()

  def __enter__(self) -> CommandStore:
    return self

  def __exit__(self, *arguments: object) -> None:
    self.close()
