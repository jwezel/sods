'''The optional authenticated TLS daemon listener.'''

from __future__ import annotations

import argparse
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from sods.cli.backend import open_store
from sods.daemon.client import DaemonStore
from sods.daemon.errors import DaemonError
from sods.daemon.server import DaemonServer
from sods.daemon.tls import TlsDaemonServer
from sods.store.store import LocalStore

pytestmark = pytest.mark.skipif(
  shutil.which('openssl') is None, reason='openssl is required'
)


def _certificate(tmp_path: Path) -> tuple[Path, Path]:
  certificate = tmp_path / 'server.crt'
  key = tmp_path / 'server.key'
  subprocess.run(
    [
      'openssl',
      'req',
      '-x509',
      '-newkey',
      'rsa:2048',
      '-nodes',
      '-keyout',
      str(key),
      '-out',
      str(certificate),
      '-days',
      '1',
      '-subj',
      '/CN=localhost',
    ],
    check=True,
    capture_output=True,
  )
  return certificate, key


def test_tls_listener_authenticates_and_serves(tmp_path: Path) -> None:
  certificate, key = _certificate(tmp_path)
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    daemon = DaemonServer(store, tmp_path / 'unix.sock')
    tls = TlsDaemonServer(daemon, '127.0.0.1', 0, certificate, key, 'secret-token')
    tls.bind()
    thread = threading.Thread(target=tls.serve_forever, daemon=True)
    thread.start()
    try:
      client = DaemonStore(
        tls_host='127.0.0.1',
        tls_port=tls.port,
        tls_token='secret-token',
      )
      try:
        assert client.store_dir == store.store_dir
        path = client.add_text_to_store('remote', b'hello')
        assert client.is_valid_path(path)
        assert client.query_path_info(path) is not None
      finally:
        client.close()
      with pytest.raises(DaemonError, match='authentication failed'):
        bad = DaemonStore(
          tls_host='127.0.0.1',
          tls_port=tls.port,
          tls_token='wrong-token',
        )
        bad.close()
    finally:
      tls.shutdown()
      thread.join(timeout=5)
      daemon.shutdown()


def test_tls_cli_backend_uses_the_token(tmp_path: Path) -> None:
  certificate, key = _certificate(tmp_path)
  token_file = tmp_path / 'token'
  token_file.write_text('secret-token\n')
  with LocalStore(
    str(tmp_path / 'store'), tmp_path / 'db.sqlite', cross_thread=True
  ) as store:
    daemon = DaemonServer(store, tmp_path / 'unix.sock')
    tls = TlsDaemonServer(daemon, '127.0.0.1', 0, certificate, key, 'secret-token')
    tls.bind()
    thread = threading.Thread(target=tls.serve_forever, daemon=True)
    thread.start()
    try:
      arguments = argparse.Namespace(
        daemon=False,
        daemon_socket=None,
        daemon_tls=f'127.0.0.1:{tls.port}',
        daemon_token_file=str(token_file),
        daemon_ca=None,
        store_dir=store.store_dir,
        db=None,
      )
      with open_store(arguments) as remote:
        assert remote.store_dir == store.store_dir
    finally:
      tls.shutdown()
      thread.join(timeout=5)
      daemon.shutdown()
