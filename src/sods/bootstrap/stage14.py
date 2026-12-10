'''Stage14: the hex14 compiler's image for a function-based program.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''fn letter(i) {
  if (i == 0) { return 104; }
  if (i == 1) { return 101; }
  if (i == 2) { return 120; }
  if (i == 3) { return 49; }
  if (i == 4) { return 52; }
  if (i == 5) { return 10; }
  return 0;
}
let i = 0;
while (i < 6) {
  putchar letter(i);
  i = i + 1;
}
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 05 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
6b 02 00 00 00 00 00 00 6b 02 00 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 53 01 00 00 55 48 89
e5 48 81 ec 10 00 00 00 48 8b 85 10 00 00 00 48
89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff 50 48 c7
c0 00 00 00 00 48 89 c1 58 48 39 c8 0f 94 c0 48
0f b6 c0 48 85 c0 0f 84 0c 00 00 00 48 c7 c0 68
00 00 00 e9 06 01 00 00 48 8b 85 f8 ff ff ff 50
48 c7 c0 01 00 00 00 48 89 c1 58 48 39 c8 0f 94
c0 48 0f b6 c0 48 85 c0 0f 84 0c 00 00 00 48 c7
c0 65 00 00 00 e9 d4 00 00 00 48 8b 85 f8 ff ff
ff 50 48 c7 c0 02 00 00 00 48 89 c1 58 48 39 c8
0f 94 c0 48 0f b6 c0 48 85 c0 0f 84 0c 00 00 00
48 c7 c0 78 00 00 00 e9 a2 00 00 00 48 8b 85 f8
ff ff ff 50 48 c7 c0 03 00 00 00 48 89 c1 58 48
39 c8 0f 94 c0 48 0f b6 c0 48 85 c0 0f 84 0c 00
00 00 48 c7 c0 31 00 00 00 e9 70 00 00 00 48 8b
85 f8 ff ff ff 50 48 c7 c0 04 00 00 00 48 89 c1
58 48 39 c8 0f 94 c0 48 0f b6 c0 48 85 c0 0f 84
0c 00 00 00 48 c7 c0 34 00 00 00 e9 3e 00 00 00
48 8b 85 f8 ff ff ff 50 48 c7 c0 05 00 00 00 48
89 c1 58 48 39 c8 0f 94 c0 48 0f b6 c0 48 85 c0
0f 84 0c 00 00 00 48 c7 c0 0a 00 00 00 e9 0c 00
00 00 48 c7 c0 00 00 00 00 e9 00 00 00 00 c9 c3
55 48 89 e5 48 81 ec 10 00 00 00 48 c7 c0 00 00
00 00 48 89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff
50 48 c7 c0 06 00 00 00 48 89 c1 58 48 39 c8 0f
9c c0 48 0f b6 c0 48 85 c0 0f 84 52 00 00 00 48
8b 85 f8 ff ff ff 50 e8 61 fe ff ff 48 81 c4 08
00 00 00 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7
c0 01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59 48
8b 85 f8 ff ff ff 50 48 c7 c0 01 00 00 00 48 89
c1 58 48 01 c8 48 89 85 f8 ff ff ff e9 88 ff ff
ff c9 b8 3c 00 00 00 31 ff 0f 05
'''

STAGE14_SOURCE = COMPILED_SOURCE
STAGE14_BINARY = assemble_hex11(STAGE14_SOURCE)
STAGE14_SHA256 = sha256(STAGE14_BINARY)

STAGE14_ARTIFACT = BootstrapArtifact(
  name='hex14-stage14',
  architecture='x86_64-linux',
  source_file='stage14.hex11',
  sha256=STAGE14_SHA256,
  description='Compiler-produced function/loop image that writes hex14',
  source=STAGE14_SOURCE,
  format='hex11',
)
