'''The source-built Kconfig and libelf tools for the kernel.'''

from __future__ import annotations

from sods.pkgs.kernel import bc, bison, elfutils, findutils, flex, zlib
from sods.pkgs.phases import Shell


def test_kernel_tool_packages_are_source_built() -> None:
  for package, name, version in (
    (bison, 'bison', '3.8.2'),
    (flex, 'flex', '2.6.4'),
    (bc, 'bc', '1.07.1'),
    (findutils, 'findutils', '4.9.0'),
    (zlib, 'zlib', '1.3.1'),
    (elfutils, 'elfutils', '0.191'),
  ):
    assert package.name == name
    assert package.version == version
    assert package.source is not None
    scripts = '\n'.join(
      step.script.value
      for phase in package.effective_phases.items
      for step in phase.steps
      if isinstance(step, Shell)
    )
    assert 'make' in scripts
    assert package.impure_host_toolchain is True
