'''Stage22: the hex22 compiler's image for function pointers.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''fn f_h(v) -> int { return 104 + v; }
fn f_e(v) -> int { return 101 + v; }
fn f_x(v) -> int { return 120 + v; }
fn f_2(v) -> int { return 50 + v; }
fn f_n(v) -> int { return 10 + v; }
fn apply(f: fnptr, v: int) -> int { return f(v); }
let p = f_h;
putchar apply(p, 0);
p = f_e;
putchar apply(p, 0);
p = f_x;
putchar apply(p, 0);
p = f_2;
putchar apply(p, 0);
p = f_2;
putchar apply(p, 0);
p = f_n;
putchar apply(p, 0);
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 07 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
9e 03 00 00 00 00 00 00 00 10 10 00 00 00 00 00
00 10 00 00 00 00 00 00 e9 58 01 00 00 55 48 89
e5 48 81 ec 10 00 00 00 48 8b 85 10 00 00 00 48
89 85 f8 ff ff ff 48 c7 c0 68 00 00 00 50 48 8b
85 f8 ff ff ff 48 89 c1 58 48 01 c8 e9 00 00 00
00 c9 c3 55 48 89 e5 48 81 ec 10 00 00 00 48 8b
85 10 00 00 00 48 89 85 f8 ff ff ff 48 c7 c0 65
00 00 00 50 48 8b 85 f8 ff ff ff 48 89 c1 58 48
01 c8 e9 00 00 00 00 c9 c3 55 48 89 e5 48 81 ec
10 00 00 00 48 8b 85 10 00 00 00 48 89 85 f8 ff
ff ff 48 c7 c0 78 00 00 00 50 48 8b 85 f8 ff ff
ff 48 89 c1 58 48 01 c8 e9 00 00 00 00 c9 c3 55
48 89 e5 48 81 ec 10 00 00 00 48 8b 85 10 00 00
00 48 89 85 f8 ff ff ff 48 c7 c0 32 00 00 00 50
48 8b 85 f8 ff ff ff 48 89 c1 58 48 01 c8 e9 00
00 00 00 c9 c3 55 48 89 e5 48 81 ec 10 00 00 00
48 8b 85 10 00 00 00 48 89 85 f8 ff ff ff 48 c7
c0 0a 00 00 00 50 48 8b 85 f8 ff ff ff 48 89 c1
58 48 01 c8 e9 00 00 00 00 c9 c3 55 48 89 e5 48
81 ec 10 00 00 00 48 8b 85 18 00 00 00 48 89 85
f8 ff ff ff 48 8b 85 10 00 00 00 48 89 85 f0 ff
ff ff 48 8b 85 f0 ff ff ff 50 48 8b 85 f8 ff ff
ff 49 89 c3 41 ff d3 48 81 c4 08 00 00 00 e9 00
00 00 00 c9 c3 55 48 89 e5 48 81 ec 10 00 00 00
48 c7 c0 7d 00 40 00 48 89 85 f8 ff ff ff 48 8b
85 f8 ff ff ff 50 48 c7 c0 00 00 00 00 50 e8 88
ff ff ff 48 81 c4 10 00 00 00 50 48 89 e6 48 c7
c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7 c7 01
00 00 00 0f 05 59 48 c7 c0 b3 00 40 00 48 89 85
f8 ff ff ff 48 8b 85 f8 ff ff ff 50 48 c7 c0 00
00 00 00 50 e8 42 ff ff ff 48 81 c4 10 00 00 00
50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0 01 00
00 00 48 c7 c7 01 00 00 00 0f 05 59 48 c7 c0 e9
00 40 00 48 89 85 f8 ff ff ff 48 8b 85 f8 ff ff
ff 50 48 c7 c0 00 00 00 00 50 e8 fc fe ff ff 48
81 c4 10 00 00 00 50 48 89 e6 48 c7 c2 01 00 00
00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f
05 59 48 c7 c0 1f 01 40 00 48 89 85 f8 ff ff ff
48 8b 85 f8 ff ff ff 50 48 c7 c0 00 00 00 00 50
e8 b6 fe ff ff 48 81 c4 10 00 00 00 50 48 89 e6
48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7
c7 01 00 00 00 0f 05 59 48 c7 c0 1f 01 40 00 48
89 85 f8 ff ff ff 48 8b 85 f8 ff ff ff 50 48 c7
c0 00 00 00 00 50 e8 70 fe ff ff 48 81 c4 10 00
00 00 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0
01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59 48 c7
c0 55 01 40 00 48 89 85 f8 ff ff ff 48 8b 85 f8
ff ff ff 50 48 c7 c0 00 00 00 00 50 e8 2a fe ff
ff 48 81 c4 10 00 00 00 50 48 89 e6 48 c7 c2 01
00 00 00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00
00 0f 05 59 c9 b8 3c 00 00 00 31 ff 0f 05 00 10
40 00 00 00 00 00 00 00 00 00 00 00 00 00
'''

STAGE22_SOURCE = COMPILED_SOURCE
STAGE22_BINARY = assemble_hex11(STAGE22_SOURCE)
STAGE22_SHA256 = sha256(STAGE22_BINARY)

STAGE22_ARTIFACT = BootstrapArtifact(
  name='hex22-stage22',
  architecture='x86_64-linux',
  source_file='stage22.hex11',
  sha256=STAGE22_SHA256,
  description='Compiler-produced function-pointer image writing hex22',
  source=STAGE22_SOURCE,
  format='hex11',
)
