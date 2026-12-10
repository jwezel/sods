'''The hex27 tokenizer seed artifact, written in the hex27 language.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.tokenizer27 import HEX27_TOKENIZER_HEX11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

HEX27_TOKENIZER_BINARY = assemble_hex11(HEX27_TOKENIZER_HEX11)
HEX27_TOKENIZER_SHA256 = sha256(HEX27_TOKENIZER_BINARY)

HEX27_TOKENIZER_ARTIFACT = BootstrapArtifact(
  name='hex27-tokenizer',
  architecture='x86_64-linux',
  source_file='hex27-tokenizer.hex11',
  sha256=HEX27_TOKENIZER_SHA256,
  description='First self-hosted compiler component: a tokenizer',
  source=HEX27_TOKENIZER_HEX11,
  format='hex11',
)
