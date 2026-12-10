'''Stage15: the hex15 compiler's image for a string/function program.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''fn show(text) { puts text; }
let message = "hex15\n";
show(message);
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
09 01 00 00 00 00 00 00 09 01 00 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 4e 00 00 00 55 48 89
e5 48 81 ec 10 00 00 00 48 8b 85 10 00 00 00 48
89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff 48 89 c6
8a 06 84 c0 0f 84 1f 00 00 00 48 c7 c2 01 00 00
00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f
05 48 ff c6 e9 d7 ff ff ff c9 c3 55 48 89 e5 48
81 ec 10 00 00 00 48 c7 c0 02 01 40 00 48 89 85
f8 ff ff ff 48 8b 85 f8 ff ff ff 50 e8 8c ff ff
ff 48 81 c4 08 00 00 00 c9 b8 3c 00 00 00 31 ff
0f 05 68 65 78 31 35 0a 00
'''

STAGE15_SOURCE = COMPILED_SOURCE
STAGE15_BINARY = assemble_hex11(STAGE15_SOURCE)
STAGE15_SHA256 = sha256(STAGE15_BINARY)

STAGE15_ARTIFACT = BootstrapArtifact(
  name='hex15-stage15',
  architecture='x86_64-linux',
  source_file='stage15.hex11',
  sha256=STAGE15_SHA256,
  description='Compiler-produced string/array image that writes hex15',
  source=STAGE15_SOURCE,
  format='hex11',
)
