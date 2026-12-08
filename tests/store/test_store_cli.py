from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main


@pytest.fixture
def store_arguments(tmp_path: Path) -> list[str]:
  return [
    'store',
    '--store-dir',
    str(tmp_path / 'store'),
    '--db',
    str(tmp_path / 'db.sqlite'),
  ]


def test_store_add_and_query(
  tmp_path: Path, store_arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
  source = tmp_path / 'source.txt'
  source.write_text('hello store')
  assert main([*store_arguments, 'add', str(source)]) == 0
  path = capsys.readouterr().out.strip()
  assert path.startswith(str(tmp_path / 'store'))

  assert main([*store_arguments, 'query', path]) == 0
  output = capsys.readouterr().out
  assert f'Path: {path}' in output
  assert 'NarHash: sha256:' in output

  assert main([*store_arguments, 'query', path, '--json']) == 0
  payload = json.loads(capsys.readouterr().out)
  assert payload['path'] == path
  assert payload['nar_size'] > 0


def test_store_add_text_and_list_paths(
  tmp_path: Path, store_arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
  assert main([*store_arguments, 'add-text', 'hello', '--name', 'greeting']) == 0
  path = capsys.readouterr().out.strip()

  assert main([*store_arguments, 'paths']) == 0
  assert path in capsys.readouterr().out

  assert main([*store_arguments, 'query', path, '--references']) == 0
  assert capsys.readouterr().out.strip() == ''


def test_store_verify_reports_tampering(
  tmp_path: Path, store_arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
  assert main([*store_arguments, 'add-text', 'good', '--name', 'tamper']) == 0
  path = Path(capsys.readouterr().out.strip())
  assert main([*store_arguments, 'verify']) == 0

  path.chmod(0o644)
  path.write_bytes(b'bad')
  assert main([*store_arguments, 'verify']) == 1
  assert 'NAR hash mismatch' in capsys.readouterr().err


def test_store_query_closure_and_referrers(
  tmp_path: Path, store_arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
  assert main([*store_arguments, 'add-text', 'dependency', '--name', 'dep']) == 0
  dependency = capsys.readouterr().out.strip()
  assert (
    main(
      [
        *store_arguments,
        'add-text',
        f'dep={dependency}',
        '--name',
        'dependent',
        '--reference',
        dependency,
      ]
    )
    == 0
  )
  dependent = capsys.readouterr().out.strip()

  assert main([*store_arguments, 'query', dependent, '--closure']) == 0
  assert set(capsys.readouterr().out.split()) == {dependency, dependent}

  assert main([*store_arguments, 'query', dependency, '--referrers']) == 0
  assert capsys.readouterr().out.strip() == dependent


def test_store_gc_respects_roots(
  tmp_path: Path, store_arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
  assert main([*store_arguments, 'add-text', 'dependency', '--name', 'dep']) == 0
  dependency = capsys.readouterr().out.strip()
  assert (
    main(
      [
        *store_arguments,
        'add-text',
        f'dep={dependency}',
        '--name',
        'dependent',
        '--reference',
        dependency,
      ]
    )
    == 0
  )
  dependent = capsys.readouterr().out.strip()

  assert main([*store_arguments, 'gc', '--root', dependent]) == 0
  assert Path(dependency).exists()
  assert Path(dependent).exists()

  assert main([*store_arguments, 'gc', '--all']) == 0
  assert not Path(dependency).exists()
  assert not Path(dependent).exists()


def test_store_gc_requires_an_explicit_scope(
  tmp_path: Path, store_arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
  assert main([*store_arguments, 'add-text', 'keep', '--name', 'keep']) == 0
  path = capsys.readouterr().out.strip()

  assert main([*store_arguments, 'gc']) == 1
  assert 'no roots' in capsys.readouterr().err
  assert Path(path).exists()

  assert main([*store_arguments, 'gc', '--all']) == 0
  assert not Path(path).exists()
