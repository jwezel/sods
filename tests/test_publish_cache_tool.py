'''Tests for the stage-4 cache publication helper.'''

from __future__ import annotations

import base64
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from sods.subst.ed25519 import SigningKey

ROOT = Path(__file__).parents[1]


def _load_tool(name: str) -> ModuleType:
  path = ROOT / 'tools' / f'{name}.py'
  spec = importlib.util.spec_from_file_location(name, path)
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  sys.modules[name] = module
  spec.loader.exec_module(module)
  return module


def test_trusted_public_key_formats_a_client_key_line() -> None:
  tool = _load_tool('publish_stage4_cache')
  key = SigningKey(b'\x03' * 32)
  expected = base64.b64encode(key.public_key.data).decode('ascii')
  assert tool.trusted_public_key('sods-cache-test', key) == (
    f'sods-cache-test:{expected}\n'
  )
