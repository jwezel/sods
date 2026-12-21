'''User configuration and built-in public substitute settings.

The optional configuration file is TOML at ``$SODS_CONFIG`` or
``$XDG_CONFIG_HOME/sods/config.toml`` (``~/.config/sods/config.toml``).
Supported keys: ``store_dir``, ``state_dir``, ``substitute_urls``,
``public_keys``.
'''

from __future__ import annotations

import json
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SUBSTITUTE_URL = 'https://cache.sods.dev/'
DEFAULT_PUBLIC_KEY = 'sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ='


@dataclass(frozen=True, slots=True)
class Config:
  '''Resolved values from the optional configuration file.'''

  store_dir: str | None = None
  state_dir: str | None = None
  substitute_urls: tuple[str, ...] | None = None
  public_keys: tuple[str, ...] | None = None


def config_path() -> Path:
  '''Return the configuration file path.'''
  configured = os.environ.get('SODS_CONFIG')
  if configured:
    return Path(configured)
  base = os.environ.get('XDG_CONFIG_HOME')
  root = Path(base) if base else Path.home() / '.config'
  return root / 'sods' / 'config.toml'


def _string(data: dict[str, object], name: str) -> str | None:
  value = data.get(name)
  if value is None:
    return None
  if not isinstance(value, str) or not value:
    raise ValueError(f'{name} must be a non-empty string')
  return value


def _string_list(data: dict[str, object], name: str) -> tuple[str, ...] | None:
  value = data.get(name)
  if value is None:
    return None
  if not isinstance(value, list) or not all(
    isinstance(item, str) and item for item in value
  ):
    raise ValueError(f'{name} must be a list of non-empty strings')
  return tuple(value)


def load_config(path: Path | None = None) -> Config:
  '''Load configuration from ``path`` or the default location.'''
  target = Path(path) if path is not None else config_path()
  if not target.is_file():
    return Config()
  try:
    data = tomllib.loads(target.read_text(encoding='utf-8'))
  except (OSError, ValueError) as error:
    raise ValueError(f'cannot read config {target}: {error}') from error
  if not isinstance(data, dict):
    raise ValueError(f'config {target} must be a TOML table')
  return Config(
    store_dir=_string(data, 'store_dir'),
    state_dir=_string(data, 'state_dir'),
    substitute_urls=_string_list(data, 'substitute_urls'),
    public_keys=_string_list(data, 'public_keys'),
  )


def write_config(config: Config, path: Path | None = None) -> Path:
  '''Write ``config`` to ``path`` or the default location.'''
  target = Path(path) if path is not None else config_path()
  lines: list[str] = []
  if config.store_dir is not None:
    lines.append(f'store_dir = {json.dumps(config.store_dir)}')
  if config.state_dir is not None:
    lines.append(f'state_dir = {json.dumps(config.state_dir)}')
  if config.substitute_urls is not None:
    values = ', '.join(json.dumps(value) for value in config.substitute_urls)
    lines.append(f'substitute_urls = [{values}]')
  if config.public_keys is not None:
    values = ', '.join(json.dumps(value) for value in config.public_keys)
    lines.append(f'public_keys = [{values}]')
  target.parent.mkdir(parents=True, exist_ok=True)
  target.write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8')
  return target


def resolve_substituters(
  explicit_urls: tuple[str, ...] | list[str] = (),
  explicit_keys: tuple[str, ...] | list[str] = (),
  *,
  allow_unsigned: bool = False,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
  '''Return ``(urls, keys)`` using CLI flags, config, then public defaults.'''
  config = load_config()
  urls = tuple(explicit_urls)
  if not urls:
    urls = (
      config.substitute_urls
      if config.substitute_urls is not None
      else (DEFAULT_SUBSTITUTE_URL,)
    )
  keys = tuple(explicit_keys)
  if not keys:
    if explicit_urls and allow_unsigned:
      keys = ()
    elif config.public_keys is not None:
      keys = config.public_keys
    else:
      keys = (DEFAULT_PUBLIC_KEY,)
  return urls, keys
