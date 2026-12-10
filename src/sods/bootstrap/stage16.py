'''Stage16: the hex16 compiler's image for a word-array program.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''let chars = word[104, 101, 120, 49, 54, 10];
let p = chars + 0;
let i = 0;
while (i < 6) {
  putchar p[i];
  i = i + 1;
}
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
7a 01 00 00 00 00 00 00 7a 01 00 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 00 00 00 00 55 48 89
e5 48 81 ec 20 00 00 00 48 c7 c0 4a 01 40 00 48
89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff 50 48 c7
c0 00 00 00 00 48 89 c1 58 48 6b c9 08 48 01 c8
48 89 85 f0 ff ff ff 48 c7 c0 00 00 00 00 48 89
85 e8 ff ff ff 48 8b 85 e8 ff ff ff 50 48 c7 c0
06 00 00 00 48 89 c1 58 48 39 c8 0f 9c c0 48 0f
b6 c0 48 85 c0 0f 84 55 00 00 00 48 8b 85 f0 ff
ff ff 50 48 8b 85 e8 ff ff ff 48 89 c1 58 48 8b
04 c8 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0
01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59 48 8b
85 e8 ff ff ff 50 48 c7 c0 01 00 00 00 48 89 c1
58 48 01 c8 48 89 85 e8 ff ff ff e9 85 ff ff ff
c9 b8 3c 00 00 00 31 ff 0f 05 68 00 00 00 00 00
00 00 65 00 00 00 00 00 00 00 78 00 00 00 00 00
00 00 31 00 00 00 00 00 00 00 36 00 00 00 00 00
00 00 0a 00 00 00 00 00 00 00
'''

STAGE16_SOURCE = COMPILED_SOURCE
STAGE16_BINARY = assemble_hex11(STAGE16_SOURCE)
STAGE16_SHA256 = sha256(STAGE16_BINARY)

STAGE16_ARTIFACT = BootstrapArtifact(
  name='hex16-stage16',
  architecture='x86_64-linux',
  source_file='stage16.hex11',
  sha256=STAGE16_SHA256,
  description='Compiler-produced word-array image that writes hex16',
  source=STAGE16_SOURCE,
  format='hex11',
)
