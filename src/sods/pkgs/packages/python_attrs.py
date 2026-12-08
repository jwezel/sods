'''attrs, converted from Guix.'''

from __future__ import annotations

from sods.pkgs.buildsystems import pyproject_build_system
from sods.pkgs.origin import origin
from sods.pkgs.package import package

python_attrs = package(
  name='python-attrs',
  version='26.1.0',
  source=origin(
    name='python-attrs-26.1.0',
    url='https://github.com/python-attrs/attrs.git',
    method='git-fetch',
    commit='26.1.0',
    recursive=True,
    directory=True,
    sha256='17gagrqbg4fg7prpsqx746frfzcml13lnzqjjsah0jqc5qxd8yaf',
  ),
  impure_host_toolchain=True,
  build_system=pyproject_build_system,
  synopsis='Attributes without boilerplate',
  description='Class decorators for the most common attribute protocols.',
  home_page='https://github.com/python-attrs/attrs/',
  license='MIT',
)
