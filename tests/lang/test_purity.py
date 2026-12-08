from __future__ import annotations

from pathlib import Path

from sods.lang.purity import check_package_modules, check_source


def test_converted_packages_are_pure() -> None:
  assert check_package_modules() == ()


def test_the_policy_reports_impure_code(tmp_path: Path) -> None:
  source = tmp_path / 'impure.py'
  source.write_text(
    'import os\n'
    'import subprocess\n'
    'import sys\n'
    'from sods.engine import BuildEngine\n'
    'def f():\n'
    '    open("/etc/passwd").read_text()\n'
    '    exec("x = 1")\n'
    '    value.read_text()\n'
    '    return id(object()), hash("x")\n',
    encoding='utf-8',
  )
  violations = check_source(source)
  messages = {violation.message for violation in violations}
  assert 'forbidden import: os' in messages
  assert 'forbidden import: subprocess' in messages
  assert 'forbidden import: sys' in messages
  assert 'forbidden import: sods.engine' in messages
  assert 'forbidden call: open' in messages
  assert 'forbidden call: exec' in messages
  assert 'forbidden call: read_text' in messages
  assert 'forbidden call: id' in messages
  assert 'forbidden call: hash' in messages


def test_clean_module_has_no_violations(tmp_path: Path) -> None:
  source = tmp_path / 'clean.py'
  source.write_text(
    'from sods.pkgs.package import package\n' 'value = package(name="demo")\n',
    encoding='utf-8',
  )
  assert check_source(source) == ()
