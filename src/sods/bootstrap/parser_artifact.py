'''The hex28 parser seed artifact, written in the hex28 language.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.parser28 import HEX28_PARSER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX28_PARSER_BINARY = assemble_hex11(HEX28_PARSER_HEX11)
HEX28_PARSER_SHA256 = sha256(HEX28_PARSER_BINARY)

HEX28_PARSER_ARTIFACT = BootstrapArtifact(
  name='hex28-parser',
  architecture='x86_64-linux',
  source_file='hex28-parser.hex11',
  sha256=HEX28_PARSER_SHA256,
  description='Second self-hosted compiler component: an AST parser',
  source=HEX28_PARSER_HEX11,
  format='hex11',
)
