'''Stage13: the hex13 compiler's image for a control-flow program.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''let i = 0;
while (i < 6) {
  if (i == 0) { putchar 104; }
  if (i == 1) { putchar 101; }
  if (i == 2) { putchar 120; }
  if (i == 3) { putchar 49; }
  if (i == 4) { putchar 51; }
  if (i == 5) { putchar 10; }
  i = i + 1;
}
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 05 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
67 02 00 00 00 00 00 00 67 02 00 00 00 00 00 00
00 10 00 00 00 00 00 00 48 c7 c0 00 00 00 00 49
89 c4 4c 89 e0 50 48 c7 c0 06 00 00 00 48 89 c1
58 48 39 c8 0f 9c c0 48 0f b6 c0 48 85 c0 0f 84
b8 01 00 00 4c 89 e0 50 48 c7 c0 00 00 00 00 48
89 c1 58 48 39 c8 0f 94 c0 48 0f b6 c0 48 85 c0
0f 84 23 00 00 00 48 c7 c0 68 00 00 00 50 48 89
e6 48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48
c7 c7 01 00 00 00 0f 05 59 4c 89 e0 50 48 c7 c0
01 00 00 00 48 89 c1 58 48 39 c8 0f 94 c0 48 0f
b6 c0 48 85 c0 0f 84 23 00 00 00 48 c7 c0 65 00
00 00 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0
01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59 4c 89
e0 50 48 c7 c0 02 00 00 00 48 89 c1 58 48 39 c8
0f 94 c0 48 0f b6 c0 48 85 c0 0f 84 23 00 00 00
48 c7 c0 78 00 00 00 50 48 89 e6 48 c7 c2 01 00
00 00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00
0f 05 59 4c 89 e0 50 48 c7 c0 03 00 00 00 48 89
c1 58 48 39 c8 0f 94 c0 48 0f b6 c0 48 85 c0 0f
84 23 00 00 00 48 c7 c0 31 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 4c 89 e0 50 48 c7 c0 04
00 00 00 48 89 c1 58 48 39 c8 0f 94 c0 48 0f b6
c0 48 85 c0 0f 84 23 00 00 00 48 c7 c0 33 00 00
00 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0 01
00 00 00 48 c7 c7 01 00 00 00 0f 05 59 4c 89 e0
50 48 c7 c0 05 00 00 00 48 89 c1 58 48 39 c8 0f
94 c0 48 0f b6 c0 48 85 c0 0f 84 23 00 00 00 48
c7 c0 0a 00 00 00 50 48 89 e6 48 c7 c2 01 00 00
00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f
05 59 4c 89 e0 50 48 c7 c0 01 00 00 00 48 89 c1
58 48 01 c8 49 89 c4 e9 26 fe ff ff 48 c7 c0 3c
00 00 00 31 ff 0f 05
'''

STAGE13_SOURCE = COMPILED_SOURCE
STAGE13_BINARY = assemble_hex11(STAGE13_SOURCE)
STAGE13_SHA256 = sha256(STAGE13_BINARY)

STAGE13_ARTIFACT = BootstrapArtifact(
  name='hex13-stage13',
  architecture='x86_64-linux',
  source_file='stage13.hex11',
  sha256=STAGE13_SHA256,
  description='Compiler-produced control-flow image that writes hex13',
  source=STAGE13_SOURCE,
  format='hex11',
)
