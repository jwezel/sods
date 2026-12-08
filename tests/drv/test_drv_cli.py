from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.hashing import sha256
from sods.core.storepath import StorePath, text_path
from sods.core.text import Text
from sods.core.values import Map
from sods.drv.canonical import drv_bytes
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.drv.output import Output, OutputKind

STORE = '/sods/store'
SYSTEM = 'x86_64-linux'


def write_closed_derivation(tmp_path: Path) -> tuple[Path, Derivation, DerivationGraph]:
  derivation = Derivation(
    'source',
    SYSTEM,
    Text('/bin/sh'),
    outputs=(Output('out', OutputKind.FIXED, sha256(b'payload')),),
  )
  graph = DerivationGraph(STORE)
  graph.add(derivation)
  paths = graph.output_paths(derivation)
  data = drv_bytes(derivation, {name: str(path) for name, path in paths.items()})
  file = tmp_path / 'source.drv'
  file.write_bytes(data)
  return file, derivation, graph


def test_drv_show(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  file, _, _ = write_closed_derivation(tmp_path)
  assert main(['drv', 'show', str(file)]) == 0
  output = capsys.readouterr().out
  assert 'Name: source' in output
  assert 'out: fixed' in output


def test_drv_show_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  file, _, _ = write_closed_derivation(tmp_path)
  assert main(['drv', 'show', str(file), '--json']) == 0
  payload = json.loads(capsys.readouterr().out)
  assert payload['name'] == 'source'
  assert payload['outputs'][0]['kind'] == 'fixed'


def test_drv_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  file, derivation, _ = write_closed_derivation(tmp_path)
  data = file.read_bytes()
  assert main(['drv', 'path', str(file)]) == 0
  expected = text_path(f'{derivation.name}.drv', sha256(data), store_dir=STORE)
  assert capsys.readouterr().out.strip() == str(expected)


def test_drv_hash(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  file, derivation, graph = write_closed_derivation(tmp_path)
  assert main(['drv', 'hash', str(file)]) == 0
  output = capsys.readouterr().out
  assert str(graph.hash(derivation)) in output
  assert str(graph.output_paths(derivation)['out']) in output


def test_drv_hash_rejects_open_derivations(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  graph = DerivationGraph(STORE)
  base = Derivation('base', SYSTEM, Text('/bin/sh'))
  base_path = graph.add(base)
  dependent = Derivation(
    'dependent',
    SYSTEM,
    Text('/bin/sh'),
    input_drvs=Map([(base_path, frozenset({'out'}))]),
  )
  graph.add(dependent)
  paths = graph.output_paths(dependent)
  file = tmp_path / 'dependent.drv'
  file.write_bytes(
    drv_bytes(dependent, {name: str(path) for name, path in paths.items()})
  )

  assert main(['drv', 'hash', str(file)]) == 1
  assert 'input derivations' in capsys.readouterr().err


def test_drv_show_reports_a_bad_hash_algorithm(
  tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  file, _, _ = write_closed_derivation(tmp_path)
  file.write_bytes(file.read_bytes().replace(b'"sha256:', b'"md5:'))
  assert main(['drv', 'show', str(file)]) == 1
  assert 'unsupported hash algorithm' in capsys.readouterr().err
