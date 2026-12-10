'''Stage20: the hex20 compiler's image for scopes and free-list reuse.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''let p = alloc(6);
p[0] = 104;
p[1] = 101;
p[2] = 120;
p[3] = 50;
p[4] = 48;
p[5] = 10;
free(p);
let q = alloc(6);
if (1) {
  let i = 0;
  while (i < 6) {
    putchar q[i];
    i = i + 1;
  }
}
free(q);
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
74 03 00 00 00 00 00 00 00 10 10 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 00 00 00 00 55 48 89
e5 48 81 ec 20 00 00 00 48 c7 c0 06 00 00 00 48
83 c0 07 48 83 e0 f8 48 83 c0 10 48 89 c1 48 8b
14 25 6c 03 40 00 49 c7 c1 6c 03 40 00 48 85 d2
0f 84 27 00 00 00 4c 8b 42 08 49 39 c8 0f 83 0b
00 00 00 49 89 d1 48 8b 12 e9 df ff ff ff 4c 8b
02 4d 89 01 48 8d 42 10 e9 3c 00 00 00 48 8b 14
25 64 03 40 00 4c 8d 04 0a 49 81 f8 00 10 50 00
0f 86 0c 00 00 00 b8 3c 00 00 00 bf 01 00 00 00
0f 05 4c 89 04 25 64 03 40 00 48 89 4a 08 48 c7
02 00 00 00 00 48 8d 42 10 48 89 85 f8 ff ff ff
48 8b 85 f8 ff ff ff 50 48 c7 c0 00 00 00 00 50
48 c7 c0 68 00 00 00 48 89 c2 59 58 88 14 08 48
8b 85 f8 ff ff ff 50 48 c7 c0 01 00 00 00 50 48
c7 c0 65 00 00 00 48 89 c2 59 58 88 14 08 48 8b
85 f8 ff ff ff 50 48 c7 c0 02 00 00 00 50 48 c7
c0 78 00 00 00 48 89 c2 59 58 88 14 08 48 8b 85
f8 ff ff ff 50 48 c7 c0 03 00 00 00 50 48 c7 c0
32 00 00 00 48 89 c2 59 58 88 14 08 48 8b 85 f8
ff ff ff 50 48 c7 c0 04 00 00 00 50 48 c7 c0 30
00 00 00 48 89 c2 59 58 88 14 08 48 8b 85 f8 ff
ff ff 50 48 c7 c0 05 00 00 00 50 48 c7 c0 0a 00
00 00 48 89 c2 59 58 88 14 08 48 8b 85 f8 ff ff
ff 48 85 c0 0f 84 17 00 00 00 48 83 e8 10 48 8b
14 25 6c 03 40 00 48 89 10 48 89 04 25 6c 03 40
00 48 c7 c0 06 00 00 00 48 83 c0 07 48 83 e0 f8
48 83 c0 10 48 89 c1 48 8b 14 25 6c 03 40 00 49
c7 c1 6c 03 40 00 48 85 d2 0f 84 27 00 00 00 4c
8b 42 08 49 39 c8 0f 83 0b 00 00 00 49 89 d1 48
8b 12 e9 df ff ff ff 4c 8b 02 4d 89 01 48 8d 42
10 e9 3c 00 00 00 48 8b 14 25 64 03 40 00 4c 8d
04 0a 49 81 f8 00 10 50 00 0f 86 0c 00 00 00 b8
3c 00 00 00 bf 01 00 00 00 0f 05 4c 89 04 25 64
03 40 00 48 89 4a 08 48 c7 02 00 00 00 00 48 8d
42 10 48 89 85 f0 ff ff ff 48 c7 c0 01 00 00 00
48 85 c0 0f 84 8a 00 00 00 48 c7 c0 00 00 00 00
48 89 85 e8 ff ff ff 48 8b 85 e8 ff ff ff 50 48
c7 c0 06 00 00 00 48 89 c1 58 48 39 c8 0f 9c c0
48 0f b6 c0 48 85 c0 0f 84 56 00 00 00 48 8b 85
f0 ff ff ff 50 48 8b 85 e8 ff ff ff 48 89 c1 58
48 0f b6 04 08 50 48 89 e6 48 c7 c2 01 00 00 00
48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f 05
59 48 8b 85 e8 ff ff ff 50 48 c7 c0 01 00 00 00
48 89 c1 58 48 01 c8 48 89 85 e8 ff ff ff e9 84
ff ff ff 48 8b 85 f0 ff ff ff 48 85 c0 0f 84 17
00 00 00 48 83 e8 10 48 8b 14 25 6c 03 40 00 48
89 10 48 89 04 25 6c 03 40 00 c9 b8 3c 00 00 00
31 ff 0f 05 00 10 40 00 00 00 00 00 00 00 00 00
00 00 00 00
'''

STAGE20_SOURCE = COMPILED_SOURCE
STAGE20_BINARY = assemble_hex11(STAGE20_SOURCE)
STAGE20_SHA256 = sha256(STAGE20_BINARY)

STAGE20_ARTIFACT = BootstrapArtifact(
  name='hex20-stage20',
  architecture='x86_64-linux',
  source_file='stage20.hex11',
  sha256=STAGE20_SHA256,
  description='Compiler-produced scope/free-list image writing hex20',
  source=STAGE20_SOURCE,
  format='hex11',
)
