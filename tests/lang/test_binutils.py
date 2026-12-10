'''The source-built binutils used by the kernel.'''

from __future__ import annotations

from sods.pkgs.kernel import binutils_2_42
from sods.pkgs.phases import Shell


def test_binutils_2_42_is_built_from_source() -> None:
  assert binutils_2_42.source is not None
  assert (
    binutils_2_42.source.sha256.base32()
    == '0058hngi16793aja9ih623mfr98dcarmf549nw38nxzwslgx9r7n'
  )
  scripts = '\n'.join(
    step.script.value
    for phase in binutils_2_42.effective_phases.items
    for step in phase.steps
    if isinstance(step, Shell)
  )
  assert 'all-binutils all-gas all-ld' in scripts
  assert 'install-binutils install-gas install-ld' in scripts
  assert '2.42' in scripts
