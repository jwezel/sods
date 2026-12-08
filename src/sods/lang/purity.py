'''A static gate for package definitions.

Package modules are evaluated in the user's Python process, so they must not
perform IO, consult the clock, or use hash-randomisation-sensitive iteration.
The real security boundary is the build sandbox; this gate keeps the evaluator
honest.
'''

from __future__ import annotations

import ast
from pathlib import Path

from sods.core.values import record

FORBIDDEN_IMPORTS = frozenset(
  {
    'builtins',
    'ctypes',
    'gc',
    'http',
    'importlib',
    'os',
    'pathlib',
    'random',
    'shutil',
    'socket',
    'subprocess',
    'sys',
    'tempfile',
    'time',
    'urllib',
  }
)
FORBIDDEN_MODULES = frozenset(
  {
    'sods.cli',
    'sods.daemon',
    'sods.engine',
    'sods.lang',
    'sods.store',
  }
)
FORBIDDEN_CALLS = frozenset(
  {
    '__import__',
    'eval',
    'exec',
    'globals',
    'hash',
    'id',
    'locals',
    'open',
  }
)
FORBIDDEN_ATTRIBUTES = frozenset(
  {
    'Popen',
    'check_output',
    'environ',
    'getenv',
    'popen',
    'read_bytes',
    'read_text',
    'run',
    'system',
    'urlopen',
    'write_bytes',
    'write_text',
  }
)


@record
class Violation:
  '''One purity violation in a package definition.'''

  path: Path
  line: int
  message: str


class _Visitor(ast.NodeVisitor):
  def __init__(self, path: Path) -> None:
    self.path = path
    self.violations: list[Violation] = []

  def violation(self, node: ast.AST, message: str) -> None:
    self.violations.append(Violation(self.path, getattr(node, 'lineno', 0), message))

  def visit_Import(self, node: ast.Import) -> None:
    for alias in node.names:
      root = alias.name.split('.', 1)[0]
      if root in FORBIDDEN_IMPORTS:
        self.violation(node, f'forbidden import: {alias.name}')
      if _forbidden_module(alias.name):
        self.violation(node, f'forbidden import: {alias.name}')
    self.generic_visit(node)

  def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
    if node.module is not None:
      root = node.module.split('.', 1)[0]
      if root in FORBIDDEN_IMPORTS:
        self.violation(node, f'forbidden import: {node.module}')
      if _forbidden_module(node.module):
        self.violation(node, f'forbidden import: {node.module}')
    self.generic_visit(node)

  def visit_Call(self, node: ast.Call) -> None:
    if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
      self.violation(node, f'forbidden call: {node.func.id}')
    if isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_ATTRIBUTES:
      self.violation(node, f'forbidden call: {node.func.attr}')
    self.generic_visit(node)


def _forbidden_module(name: str) -> bool:
  return any(
    name == module or name.startswith(module + '.') for module in FORBIDDEN_MODULES
  )


def check_source(path: Path) -> tuple[Violation, ...]:
  '''Return the purity violations in one Python file.'''
  tree = ast.parse(Path(path).read_text(encoding='utf-8'), filename=str(path))
  visitor = _Visitor(Path(path))
  visitor.visit(tree)
  return tuple(visitor.violations)


def check_package_modules() -> tuple[Violation, ...]:
  '''Check every package definition module under ``sods/pkgs/packages``.'''
  package_root = Path(__file__).resolve().parent.parent / 'pkgs' / 'packages'
  violations: list[Violation] = []
  for path in sorted(package_root.rglob('*.py')):
    violations.extend(check_source(path))
  return tuple(violations)
