'''Stage18: the hex18 compiler's image for nested structs and struct arrays.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''struct Pair { a: int; b: int; }
struct Message { head: Pair; tail: int; }
fn first(p: Pair) -> int { return p.a; }
let pairs = [Pair { a: 104, b: 101 }, Pair { a: 120, b: 49 }];
let m = Message { head: Pair { a: 56, b: 10 }, tail: 0 };
putchar first(pairs[0]);
putchar pairs[0].b;
putchar pairs[1].a;
putchar pairs[1].b;
putchar m.head.a;
putchar m.head.b;
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
7a 02 00 00 00 00 00 00 7a 02 00 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 2e 00 00 00 55 48 89
e5 48 81 ec 10 00 00 00 48 8b 85 10 00 00 00 48
89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff 48 8b 80
00 00 00 00 e9 00 00 00 00 c9 c3 55 48 89 e5 48
81 ec 10 00 00 00 48 c7 c0 42 02 40 00 48 89 85
f8 ff ff ff 48 c7 c0 62 02 40 00 48 89 85 f0 ff
ff ff 48 8b 85 f8 ff ff ff 50 48 c7 c0 00 00 00
00 48 89 c1 58 48 69 c9 10 00 00 00 48 01 c8 50
e8 88 ff ff ff 48 81 c4 08 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 48 8b 85 f8 ff ff ff 50
48 c7 c0 00 00 00 00 48 89 c1 58 48 69 c9 10 00
00 00 48 01 c8 48 8b 80 08 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 48 8b 85 f8 ff ff ff 50
48 c7 c0 01 00 00 00 48 89 c1 58 48 69 c9 10 00
00 00 48 01 c8 48 8b 80 00 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 48 8b 85 f8 ff ff ff 50
48 c7 c0 01 00 00 00 48 89 c1 58 48 69 c9 10 00
00 00 48 01 c8 48 8b 80 08 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 48 8b 85 f0 ff ff ff 48
05 00 00 00 00 48 8b 80 00 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 48 8b 85 f0 ff ff ff 48
05 00 00 00 00 48 8b 80 08 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 c9 b8 3c 00 00 00 31 ff
0f 05 68 00 00 00 00 00 00 00 65 00 00 00 00 00
00 00 78 00 00 00 00 00 00 00 31 00 00 00 00 00
00 00 38 00 00 00 00 00 00 00 0a 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00
'''

STAGE18_SOURCE = COMPILED_SOURCE
STAGE18_BINARY = assemble_hex11(STAGE18_SOURCE)
STAGE18_SHA256 = sha256(STAGE18_BINARY)

STAGE18_ARTIFACT = BootstrapArtifact(
  name='hex18-stage18',
  architecture='x86_64-linux',
  source_file='stage18.hex11',
  sha256=STAGE18_SHA256,
  description='Compiler-produced nested-struct/array image writing hex18',
  source=STAGE18_SOURCE,
  format='hex11',
)
