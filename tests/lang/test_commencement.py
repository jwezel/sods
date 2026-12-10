'''Offline tests for the first source-built bootstrap tool.'''

from __future__ import annotations

from sods.pkgs.bootstrap import bootstrap_binaries
from sods.pkgs.commencement import gnu_make
from sods.pkgs.package import Package
from sods.pkgs.phases import Shell


def _scripts(package: Package) -> str:
  return '\n'.join(
    step.script.value
    for phase in package.effective_phases.items
    for step in phase.steps
    if isinstance(step, Shell)
  )


def test_gnu_make_is_a_pure_bootstrap_build() -> None:
  assert gnu_make.builder is bootstrap_binaries
  assert gnu_make.impure_host_toolchain is False
  assert gnu_make.source is not None
  assert (
    gnu_make.source.sha256.base32()
    == '1cwgcmwdn7gqn5da2ia91gkyiqs9birr10sy5ykpkaxzcwfzn5nx'
  )
  assert {package.name for package in gnu_make.inputs} == {
    'bootstrap-binaries',
    'bootstrap-binutils',
    'bootstrap-gcc',
    'bootstrap-glibc',
    'bootstrap-linux-headers',
  }
  scripts = _scripts(gnu_make)
  assert '--without-guile' in scripts
  assert '--disable-nls' in scripts
  assert '--disable-dependency-tracking' in scripts
  assert './build.sh' in scripts
  assert './make install' in scripts
