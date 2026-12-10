from __future__ import annotations

import base64
from pathlib import Path

from sods.cli.main import main
from sods.store.store import LocalStore
from sods.subst.ed25519 import PublicKey
from sods.subst.narinfo import NarInfo


def test_keygen_and_signed_cache(tmp_path: Path) -> None:
  secret = tmp_path / 'key.sec'
  public = tmp_path / 'key.pub'
  assert (
    main(
      [
        'cache',
        'keygen',
        '--secret',
        str(secret),
        '--public',
        str(public),
        '--name',
        'test',
      ]
    )
    == 0
  )
  assert len(secret.read_text().strip()) == 64
  assert secret.stat().st_mode & 0o777 == 0o600
  assert public.read_text().startswith('test:')
  assert main(['cache', 'keygen', '--secret', str(secret)]) == 1

  store_dir = tmp_path / 'store'
  with LocalStore(str(store_dir), tmp_path / 'db.sqlite') as store:
    path = store.add_text_to_store('cached', b'cached')
    assert (
      main(
        [
          'cache',
          'add',
          '--cache',
          str(tmp_path / 'cache'),
          '--key',
          str(secret),
          '--key-name',
          'test',
          '--store-dir',
          str(store_dir),
          '--db',
          str(tmp_path / 'db.sqlite'),
          str(path),
        ]
      )
      == 0
    )

  narinfo = NarInfo.parse(
    (tmp_path / 'cache' / f'{path.hash_part}.narinfo').read_text(encoding='utf-8'),
    str(store_dir),
  )
  name, _, encoded = public.read_text().strip().partition(':')
  key = PublicKey(base64.b64decode(encoded))
  assert narinfo.verify({name: key})


def test_unsigned_cache_add(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  with LocalStore(str(store_dir), tmp_path / 'db.sqlite') as store:
    path = store.add_text_to_store('plain', b'plain')
    assert (
      main(
        [
          'cache',
          'add',
          '--cache',
          str(tmp_path / 'cache'),
          '--store-dir',
          str(store_dir),
          '--db',
          str(tmp_path / 'db.sqlite'),
          str(path),
        ]
      )
      == 0
    )
  assert (tmp_path / 'cache' / f'{path.hash_part}.narinfo').exists()


def test_cache_add_rejects_a_bad_key(tmp_path: Path) -> None:
  key = tmp_path / 'bad.key'
  key.write_text('not hex', encoding='utf-8')
  assert (
    main(
      [
        'cache',
        'add',
        '--cache',
        str(tmp_path / 'cache'),
        '--key',
        str(key),
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
        '/sods/store/' + '0' * 32 + '-probe',
      ]
    )
    == 1
  )
