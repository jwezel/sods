'''Stage17: the hex17 compiler's image for typed signatures and structs.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''struct Pair { a: int; b: int; }
fn first(s: ptr8) -> int { return s[0]; }
fn nth(s: ptr8, n: int) -> ptr8 { return s + n; }
let pair = Pair { a: 101, b: 120 };
let text = "hex17\n";
putchar first(text);
putchar pair.a;
putchar pair.b;
putchar first(nth(text, 3));
putchar first(nth(text, 4));
putchar 10;
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
72 02 00 00 00 00 00 00 72 02 00 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 7c 00 00 00 55 48 89
e5 48 81 ec 10 00 00 00 48 8b 85 10 00 00 00 48
89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff 50 48 c7
c0 00 00 00 00 48 89 c1 58 48 0f b6 04 08 e9 00
00 00 00 c9 c3 55 48 89 e5 48 81 ec 10 00 00 00
48 8b 85 18 00 00 00 48 89 85 f8 ff ff ff 48 8b
85 10 00 00 00 48 89 85 f0 ff ff ff 48 8b 85 f8
ff ff ff 50 48 8b 85 f0 ff ff ff 48 89 c1 58 48
01 c8 e9 00 00 00 00 c9 c3 55 48 89 e5 48 81 ec
10 00 00 00 48 c7 c0 5b 02 40 00 48 89 85 f8 ff
ff ff 48 c7 c0 6b 02 40 00 48 89 85 f0 ff ff ff
48 8b 85 f0 ff ff ff 50 e8 50 ff ff ff 48 81 c4
08 00 00 00 50 48 89 e6 48 c7 c2 01 00 00 00 48
c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59
48 8b 85 f8 ff ff ff 48 8b 80 00 00 00 00 50 48
89 e6 48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00
48 c7 c7 01 00 00 00 0f 05 59 48 8b 85 f8 ff ff
ff 48 8b 80 08 00 00 00 50 48 89 e6 48 c7 c2 01
00 00 00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00
00 0f 05 59 48 8b 85 f0 ff ff ff 50 48 c7 c0 03
00 00 00 50 e8 fc fe ff ff 48 81 c4 10 00 00 00
50 e8 b7 fe ff ff 48 81 c4 08 00 00 00 50 48 89
e6 48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48
c7 c7 01 00 00 00 0f 05 59 48 8b 85 f0 ff ff ff
50 48 c7 c0 04 00 00 00 50 e8 b7 fe ff ff 48 81
c4 10 00 00 00 50 e8 72 fe ff ff 48 81 c4 08 00
00 00 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0
01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59 48 c7
c0 0a 00 00 00 50 48 89 e6 48 c7 c2 01 00 00 00
48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f 05
59 c9 b8 3c 00 00 00 31 ff 0f 05 65 00 00 00 00
00 00 00 78 00 00 00 00 00 00 00 68 65 78 31 37
0a 00
'''

STAGE17_SOURCE = COMPILED_SOURCE
STAGE17_BINARY = assemble_hex11(STAGE17_SOURCE)
STAGE17_SHA256 = sha256(STAGE17_BINARY)

STAGE17_ARTIFACT = BootstrapArtifact(
  name='hex17-stage17',
  architecture='x86_64-linux',
  source_file='stage17.hex11',
  sha256=STAGE17_SHA256,
  description='Compiler-produced typed-signature/struct image writing hex17',
  source=STAGE17_SOURCE,
  format='hex11',
)
