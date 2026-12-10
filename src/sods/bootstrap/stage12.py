'''Stage12: the hex12 compiler's image for a program that prints hex12.'''

from __future__ import annotations

from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.manifest import BootstrapArtifact
from sods.core.hashing import sha256

PROGRAM_SOURCE = '''putchar 104;
putchar 101;
putchar 120;
putchar 49;
putchar 50;
putchar 10;
'''

COMPILED_SOURCE = '''7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
02 00 3e 00 01 00 00 00 78 00 40 00 00 00 00 00
40 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 40 00 38 00 01 00 00 00 00 00 00 00
01 00 00 00 05 00 00 00 00 00 00 00 00 00 00 00
00 00 40 00 00 00 00 00 00 00 40 00 00 00 00 00
55 01 00 00 00 00 00 00 55 01 00 00 00 00 00 00
00 10 00 00 00 00 00 00 48 c7 c0 68 00 00 00 50
48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0 01 00 00
00 48 c7 c7 01 00 00 00 0f 05 59 48 c7 c0 65 00
00 00 50 48 89 e6 48 c7 c2 01 00 00 00 48 c7 c0
01 00 00 00 48 c7 c7 01 00 00 00 0f 05 59 48 c7
c0 78 00 00 00 50 48 89 e6 48 c7 c2 01 00 00 00
48 c7 c0 01 00 00 00 48 c7 c7 01 00 00 00 0f 05
59 48 c7 c0 31 00 00 00 50 48 89 e6 48 c7 c2 01
00 00 00 48 c7 c0 01 00 00 00 48 c7 c7 01 00 00
00 0f 05 59 48 c7 c0 32 00 00 00 50 48 89 e6 48
c7 c2 01 00 00 00 48 c7 c0 01 00 00 00 48 c7 c7
01 00 00 00 0f 05 59 48 c7 c0 0a 00 00 00 50 48
89 e6 48 c7 c2 01 00 00 00 48 c7 c0 01 00 00 00
48 c7 c7 01 00 00 00 0f 05 59 48 c7 c0 3c 00 00
00 31 ff 0f 05
'''

STAGE12_SOURCE = COMPILED_SOURCE
STAGE12_BINARY = assemble_hex11(STAGE12_SOURCE)
STAGE12_SHA256 = sha256(STAGE12_BINARY)

STAGE12_ARTIFACT = BootstrapArtifact(
  name='hex12-stage12',
  architecture='x86_64-linux',
  source_file='stage12.hex11',
  sha256=STAGE12_SHA256,
  description='Compiler-produced image that writes hex12 and exits 0',
  source=STAGE12_SOURCE,
  format='hex11',
)
