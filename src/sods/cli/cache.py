'''``sods cache``: signing keys and local binary caches.'''

from __future__ import annotations

import argparse
import base64
import os
import secrets
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sods.cli.backend import add_daemon_option, open_store
from sods.core.errors import SodsError
from sods.core.storepath import StorePath
from sods.store.layout import default_db_path, default_store_dir
from sods.subst.cache import LocalBinaryCache
from sods.subst.ed25519 import SigningKey


def _add_store_options(parser: argparse.ArgumentParser) -> None:
  parser.add_argument('--store-dir', default=default_store_dir())
  parser.add_argument('--db', default=str(default_db_path()))
  add_daemon_option(parser)


def add_cache_parser(
  subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
  '''Register the ``cache`` command and its subcommands.'''
  cache = subparsers.add_parser('cache', help='manage signing keys and caches')
  commands = cache.add_subparsers(dest='cache_command', required=True)

  keygen = commands.add_parser('keygen', help='generate an Ed25519 cache key')
  keygen.add_argument('--secret', required=True, metavar='FILE')
  keygen.add_argument('--public', default=None, metavar='FILE')
  keygen.add_argument('--name', default='sods-cache-1')

  add = commands.add_parser('add', help='publish store paths into a cache')
  _add_store_options(add)
  add.add_argument('--cache', required=True, metavar='DIR')
  add.add_argument(
    '--key',
    default=None,
    metavar='FILE',
    help='secret key from `sods cache keygen` (omit for an unsigned cache)',
  )
  add.add_argument('--key-name', default='sods-cache-1')
  add.add_argument('paths', nargs='+', metavar='PATH')

  serve = commands.add_parser('serve', help='serve a cache over HTTP')
  serve.add_argument('--cache', required=True, metavar='DIR')
  serve.add_argument('--listen', default='127.0.0.1:8080', metavar='HOST:PORT')


def run_cache_command(arguments: argparse.Namespace) -> int:
  '''Dispatch ``sods cache``.'''
  try:
    if arguments.cache_command == 'keygen':
      return _keygen(arguments)
    if arguments.cache_command == 'add':
      return _add(arguments)
    if arguments.cache_command == 'serve':
      return _serve(arguments)
  except (OSError, SodsError, ValueError) as error:
    print(f'sods: {error}', file=sys.stderr)
    return 1
  print('sods: unknown cache command', file=sys.stderr)
  return 2


def _keygen(arguments: argparse.Namespace) -> int:
  secret_path = Path(arguments.secret)
  public_path = (
    Path(arguments.public)
    if arguments.public is not None
    else secret_path.with_suffix(secret_path.suffix + '.pub')
  )
  for path in (secret_path, public_path):
    if path.exists():
      raise SodsError(f'refusing to overwrite {path}')
  key = SigningKey(secrets.token_bytes(32))
  secret_path.parent.mkdir(parents=True, exist_ok=True)
  public_path.parent.mkdir(parents=True, exist_ok=True)
  secret_path.write_text(key.seed.hex() + '\n', encoding='utf-8')
  os.chmod(secret_path, 0o600)
  encoded = base64.b64encode(key.public_key.data).decode('ascii')
  public_path.write_text(f'{arguments.name}:{encoded}\n', encoding='utf-8')
  print(secret_path)
  print(public_path)
  return 0


def _add(arguments: argparse.Namespace) -> int:
  signing_key: SigningKey | None = None
  if arguments.key is not None:
    try:
      seed = bytes.fromhex(Path(arguments.key).read_text(encoding='utf-8').strip())
    except ValueError as error:
      raise SodsError(f'invalid secret key {arguments.key}: {error}') from error
    signing_key = SigningKey(seed)
  cache = LocalBinaryCache(
    Path(arguments.cache),
    signing_key=signing_key,
    key_name=arguments.key_name,
  )
  with open_store(arguments) as store:
    for raw in arguments.paths:
      path = StorePath.parse(raw, store.store_dir)
      info = cache.add(store, path)
      print(info.store_path)
  return 0


def _serve(arguments: argparse.Namespace) -> int:
  host, separator, port_text = arguments.listen.rpartition(':')
  if not separator or not port_text.isdigit():
    raise SodsError(f'invalid listen address: {arguments.listen}')
  root = Path(arguments.cache)
  if not root.is_dir():
    raise SodsError(f'cache directory does not exist: {root}')
  handler = partial(SimpleHTTPRequestHandler, directory=str(root))
  server = ThreadingHTTPServer((host or '127.0.0.1', int(port_text)), handler)
  bound_host, bound_port = server.server_address[:2]
  print(f'serving {root} on http://{bound_host}:{bound_port}', flush=True)
  try:
    server.serve_forever()
  except KeyboardInterrupt:
    pass
  finally:
    server.server_close()
  return 0
