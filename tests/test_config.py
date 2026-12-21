'''Tests for configuration handling and default substituters.'''

from __future__ import annotations

from pathlib import Path

import pytest

from sods import config as sods_config
from sods.store import layout


def test_missing_config_has_no_overrides(tmp_path: Path) -> None:
  config = sods_config.load_config(tmp_path / 'missing.toml')
  assert config.store_dir is None
  assert config.state_dir is None
  assert config.substitute_urls is None
  assert config.public_keys is None


def test_config_parses_and_round_trips(tmp_path: Path) -> None:
  path = tmp_path / 'sods' / 'config.toml'
  original = sods_config.Config(
    store_dir='/tmp/custom-store',
    state_dir='/tmp/custom-state',
    substitute_urls=('https://cache.example/',),
    public_keys=('example:abc',),
  )
  sods_config.write_config(original, path)
  assert sods_config.load_config(path) == original


def test_config_rejects_wrong_types(tmp_path: Path) -> None:
  path = tmp_path / 'config.toml'
  path.write_text('substitute_urls = "https://cache.example/"\n', encoding='utf-8')
  with pytest.raises(ValueError):
    sods_config.load_config(path)


def test_layout_uses_config_and_env_overrides(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  path = tmp_path / 'config.toml'
  path.write_text(
    'store_dir = "/tmp/cfg-store"\nstate_dir = "/tmp/cfg-state"\n',
    encoding='utf-8',
  )
  monkeypatch.setenv('SODS_CONFIG', str(path))
  monkeypatch.delenv('SODS_STORE', raising=False)
  monkeypatch.delenv('SODS_STATE_DIR', raising=False)
  assert layout.default_store_dir() == '/tmp/cfg-store'
  assert layout.default_state_dir() == Path('/tmp/cfg-state')
  monkeypatch.setenv('SODS_STORE', '/tmp/env-store')
  monkeypatch.setenv('SODS_STATE_DIR', '/tmp/env-state')
  assert layout.default_store_dir() == '/tmp/env-store'
  assert layout.default_state_dir() == Path('/tmp/env-state')


def test_resolve_substituters_defaults_to_public_cache(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  monkeypatch.setenv('SODS_CONFIG', str(tmp_path / 'missing.toml'))
  urls, keys = sods_config.resolve_substituters()
  assert urls == (sods_config.DEFAULT_SUBSTITUTE_URL,)
  assert keys == (sods_config.DEFAULT_PUBLIC_KEY,)


def test_resolve_substituters_respects_cli_overrides_and_unsigned(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  monkeypatch.setenv('SODS_CONFIG', str(tmp_path / 'missing.toml'))
  urls, keys = sods_config.resolve_substituters(
    ('https://cache.example/',), ('example:abc',)
  )
  assert urls == ('https://cache.example/',)
  assert keys == ('example:abc',)
  urls, keys = sods_config.resolve_substituters(
    ('file:///tmp/cache',), (), allow_unsigned=True
  )
  assert urls == ('file:///tmp/cache',)
  assert keys == ()


def test_resolve_substituters_reads_config_and_can_disable(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  path = tmp_path / 'config.toml'
  path.write_text(
    'substitute_urls = ["https://cache.example/"]\n' 'public_keys = ["example:abc"]\n',
    encoding='utf-8',
  )
  monkeypatch.setenv('SODS_CONFIG', str(path))
  assert sods_config.resolve_substituters() == (
    ('https://cache.example/',),
    ('example:abc',),
  )
  path.write_text('substitute_urls = []\n', encoding='utf-8')
  assert sods_config.resolve_substituters() == ((), (sods_config.DEFAULT_PUBLIC_KEY,))
