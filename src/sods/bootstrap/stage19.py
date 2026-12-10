'''Stage19: the hex19 compiler's image for a dynamic buffer.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''let text = word[104, 101, 120, 49, 57, 10];
let p = alloc(6);
let i = 0;
while (i < 6) {
  p[i] = text[i];
  i = i + 1;
}
i = 0;
while (i < 6) {
  putchar p[i];
  i = i + 1;
}
free(p);
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
38 02 00 00 00 00 00 00 00 10 10 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 00 00 00 00 55 48 89
e5 48 81 ec 20 00 00 00 48 c7 c0 08 02 40 00 48
89 85 f8 ff ff ff 48 c7 c0 06 00 00 00 48 83 c0
07 48 83 e0 f8 48 89 c1 48 8b 14 25 00 02 40 00
48 89 d0 48 01 c8 48 3d 00 10 50 00 0f 86 0c 00
00 00 b8 3c 00 00 00 bf 01 00 00 00 0f 05 48 89
04 25 00 02 40 00 48 89 d0 48 89 85 f0 ff ff ff
48 c7 c0 00 00 00 00 48 89 85 e8 ff ff ff 48 8b
85 e8 ff ff ff 50 48 c7 c0 06 00 00 00 48 89 c1
58 48 39 c8 0f 9c c0 48 0f b6 c0 48 85 c0 0f 84
51 00 00 00 48 8b 85 f0 ff ff ff 50 48 8b 85 e8
ff ff ff 50 48 8b 85 f8 ff ff ff 50 48 8b 85 e8
ff ff ff 48 89 c1 58 48 8b 04 c8 48 89 c2 59 58
88 14 08 48 8b 85 e8 ff ff ff 50 48 c7 c0 01 00
00 00 48 89 c1 58 48 01 c8 48 89 85 e8 ff ff ff
e9 89 ff ff ff 48 c7 c0 00 00 00 00 48 89 85 e8
ff ff ff 48 8b 85 e8 ff ff ff 50 48 c7 c0 06 00
00 00 48 89 c1 58 48 39 c8 0f 9c c0 48 0f b6 c0
48 85 c0 0f 84 56 00 00 00 48 8b 85 f0 ff ff ff
50 48 8b 85 e8 ff ff ff 48 89 c1 58 48 0f b6 04
08 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0 01
00 00 00 48 c7 c7 01 00 00 00 0f 05 59 48 8b 85
e8 ff ff ff 50 48 c7 c0 01 00 00 00 48 89 c1 58
48 01 c8 48 89 85 e8 ff ff ff e9 84 ff ff ff 48
8b 85 f0 ff ff ff c9 b8 3c 00 00 00 31 ff 0f 05
00 10 40 00 00 00 00 00 68 00 00 00 00 00 00 00
65 00 00 00 00 00 00 00 78 00 00 00 00 00 00 00
31 00 00 00 00 00 00 00 39 00 00 00 00 00 00 00
0a 00 00 00 00 00 00 00
'''

STAGE19_SOURCE = COMPILED_SOURCE
STAGE19_BINARY = assemble_hex11(STAGE19_SOURCE)
STAGE19_SHA256 = sha256(STAGE19_BINARY)

STAGE19_ARTIFACT = BootstrapArtifact(
  name='hex19-stage19',
  architecture='x86_64-linux',
  source_file='stage19.hex11',
  sha256=STAGE19_SHA256,
  description='Compiler-produced allocator/buffer image writing hex19',
  source=STAGE19_SOURCE,
  format='hex11',
)
