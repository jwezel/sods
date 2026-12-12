'''C3s builds of the converted packages that work with the host toolchain.

Skipped by default; run with ``poetry run pytest -m network``.
'''

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from sods.core.hashing import sha256
from sods.engine.build import BuildEngine
from sods.engine.sandbox import BwrapSandbox
from sods.lang.plan import PackagePlan
from sods.pkgs import package_by_name
from sods.store.store import LocalStore

pytestmark = [pytest.mark.network, pytest.mark.slow]

PACKAGES = (
  'bash',
  'bc',
  'bison',
  'bzip2',
  'coreutils',
  'diffutils',
  'ed',
  'file',
  'flex',
  'gawk',
  'findutils',
  'grep',
  'gzip',
  # hello is pure and builds the whole bootstrap chain; it has its own test
  'lzip',
  'm4',
  'ncurses',
  'make',
  'patch',
  'readline',
  'sed',
  'which',
  'xz',
  'zlib',
  'sqlite',
  'tar',
  'zstd',
)


@pytest.mark.skipif(
  shutil.which('bwrap') is None
  or shutil.which('gcc') is None
  or shutil.which('make') is None
  or shutil.which('tar') is None,
  reason='bubblewrap, gcc, make, and tar are required',
)
@pytest.mark.parametrize('name', PACKAGES)
def test_build_converted_package(name: str, tmp_path: Path) -> None:
  package = package_by_name(name)
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as store:
    plan = PackagePlan(store)
    derivation = plan.derivation(package)
    engine = BuildEngine(store, plan.graph, BwrapSandbox(), log_dir=tmp_path / 'log')
    result = engine.build(derivation)
    output = Path(result.outputs['out'].path)
    assert output.exists()
    assert store.verify() == ()

    checked = engine.build(derivation, check=True)
    assert checked.built is True
    assert checked.outputs == result.outputs

    if name == 'diffutils':
      run = subprocess.run(
        [str(output / 'bin/diff'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'diff' in run.stdout.lower()
    elif name == 'ed':
      run = subprocess.run(
        [str(output / 'bin/ed'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'ed' in run.stdout.lower()
      target = tmp_path / 'edit.txt'
      target.write_text('hello\n', encoding='utf-8')
      subprocess.run(
        [str(output / 'bin/ed'), '-s', str(target)],
        input='1s/hello/goodbye/\nw\nq\n',
        text=True,
        check=True,
      )
      assert target.read_text() == 'goodbye\n'
    elif name == 'file':
      run = subprocess.run(
        [str(output / 'bin/file'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'file' in run.stdout.lower()
      payload = tmp_path / 'payload.txt'
      payload.write_text('plain text\n', encoding='utf-8')
      guessed = subprocess.run(
        [str(output / 'bin/file'), str(payload)],
        capture_output=True,
        text=True,
        check=True,
      )
      assert 'text' in guessed.stdout.lower()
    elif name == 'findutils':
      run = subprocess.run(
        [str(output / 'bin/find'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'find' in run.stdout.lower()
      (tmp_path / 'marker').write_text('')
      found = subprocess.run(
        [str(output / 'bin/find'), str(tmp_path), '-name', 'marker'],
        capture_output=True,
        text=True,
        check=True,
      )
      assert found.stdout.strip().endswith('marker')
    elif name == 'flex':
      run = subprocess.run(
        [str(output / 'bin/flex'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0, run.stderr
      assert 'flex' in run.stdout.lower()
      grammar = tmp_path / 'scanner.l'
      grammar.write_text('%%\n.  ECHO;\n%%\n', encoding='utf-8')
      subprocess.run(
        [str(output / 'bin/flex'), '-o', str(tmp_path / 'lex.yy.c'), str(grammar)],
        check=True,
      )
      assert (tmp_path / 'lex.yy.c').is_file()
    elif name == 'gawk':
      run = subprocess.run(
        [str(output / 'bin/gawk'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0, run.stderr
      assert 'awk' in run.stdout.lower()
      computed = subprocess.run(
        [str(output / 'bin/gawk'), 'BEGIN { print 1 + 1 }'],
        capture_output=True,
        text=True,
        check=True,
      )
      assert computed.stdout == '2\n'
    elif name == 'grep':
      run = subprocess.run(
        [str(output / 'bin/grep'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'grep' in run.stdout.lower()
      matched = subprocess.run(
        [str(output / 'bin/grep'), '-E', 'h.llo'],
        input='hello world\n',
        capture_output=True,
        text=True,
        check=True,
      )
      assert matched.stdout == 'hello world\n'
    elif name == 'gzip':
      run = subprocess.run(
        [str(output / 'bin/gzip'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'gzip' in run.stdout.lower()
      assert (output / 'bin/gunzip').exists()
    elif name == 'lzip':
      run = subprocess.run(
        [str(output / 'bin/lzip'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'lzip' in run.stdout.lower()
      compressed = subprocess.run(
        [str(output / 'bin/lzip'), '-c'],
        input=b'lzip payload\n',
        capture_output=True,
        check=True,
      )
      restored = subprocess.run(
        [str(output / 'bin/lzip'), '-d', '-c'],
        input=compressed.stdout,
        capture_output=True,
        check=True,
      )
      assert restored.stdout == b'lzip payload\n'
    elif name == 'm4':
      run = subprocess.run(
        [str(output / 'bin/m4'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0, run.stderr
      assert 'm4' in run.stdout.lower()
      expanded = subprocess.run(
        [str(output / 'bin/m4')],
        input='define(x, 42)x\n',
        capture_output=True,
        text=True,
        check=True,
      )
      assert expanded.stdout == '42\n'
    elif name == 'make':
      run = subprocess.run(
        [str(output / 'bin/make'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'make' in run.stdout.lower()
      project = tmp_path / 'project'
      project.mkdir()
      (project / 'Makefile').write_text(
        'all:\n\tprintf built > out.txt\n', encoding='utf-8'
      )
      subprocess.run([str(output / 'bin/make')], cwd=project, check=True)
      assert (project / 'out.txt').read_text() == 'built'
    elif name == 'patch':
      run = subprocess.run(
        [str(output / 'bin/patch'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'patch' in run.stdout.lower()
      target = tmp_path / 'file.txt'
      target.write_text('hello\n', encoding='utf-8')
      change = tmp_path / 'change.diff'
      change.write_text(
        '--- a/file.txt\n' '+++ b/file.txt\n' '@@ -1 +1 @@\n' '-hello\n' '+goodbye\n',
        encoding='utf-8',
      )
      subprocess.run(
        [str(output / 'bin/patch'), '-p1', '-i', str(change)],
        cwd=tmp_path,
        check=True,
      )
      assert target.read_text() == 'goodbye\n'
    elif name == 'zstd':
      run = subprocess.run(
        [str(output / 'bin/zstd'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert '1.5.7' in run.stdout
      lib = Path(result.outputs['lib'].path)
      static = Path(result.outputs['static'].path)
      assert (lib / 'lib/libzstd.so').exists()
      assert (lib / 'include/zstd.h').exists()
      assert (static / 'lib/libzstd.a').exists()
      pc = lib / 'lib/pkgconfig/libzstd.pc'
      assert f'prefix={lib}/' in pc.read_text(encoding='utf-8')
      payload = b'hello zstd\n'
      packed = subprocess.run(
        [str(output / 'bin/zstd'), '-q', '-c'],
        input=payload,
        capture_output=True,
        check=True,
      ).stdout
      unpacked = subprocess.run(
        [str(output / 'bin/zstd'), '-d', '-q', '-c'],
        input=packed,
        capture_output=True,
        check=True,
      ).stdout
      assert unpacked == payload
    elif name == 'ncurses':
      assert (output / 'lib/libncursesw.so').exists()
      assert (output / 'lib/libncurses.so').exists()
      assert (output / 'include/curses.h').exists()
      assert (output / 'bin/ncursesw6-config').exists()
      doc = Path(result.outputs['doc'].path)
      man = doc / 'share/man'
      assert man.is_dir()
      assert any(path.is_file() for path in man.rglob('*'))
    elif name == 'readline':
      assert (output / 'lib/libreadline.so').exists()
      assert (output / 'include/readline/readline.h').exists()
    elif name == 'sed':
      run = subprocess.run(
        [str(output / 'bin/sed'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'sed' in run.stdout.lower()
      edited = subprocess.run(
        [str(output / 'bin/sed'), 's/hello/goodbye/'],
        input='hello world\n',
        capture_output=True,
        text=True,
        check=True,
      )
      assert edited.stdout == 'goodbye world\n'
    elif name == 'hello':
      run = subprocess.run(
        [str(output / 'bin/hello'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'hello' in run.stdout.lower()
      assert (output / 'share/info/hello.info.gz').exists()
      assert not (output / 'share/info/dir').exists()
      assert (output / 'share/doc/hello-2.12.3/COPYING').exists()
    elif name == 'sqlite':
      assert (output / 'bin/sqlite3').exists()
      static = Path(result.outputs['static'].path)
      assert (static / 'lib/libsqlite3.a').exists()
      assert not (output / 'lib/libsqlite3.a').exists()
    elif name == 'tar':
      man = output / 'share/man/man1'
      assert any(path.suffix == '.zst' for path in man.iterdir())
      run = subprocess.run(
        [str(output / 'bin/tar'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'tar' in run.stdout.lower()
      payload = tmp_path / 'payload.txt'
      payload.write_text('tar payload\n', encoding='utf-8')
      archive = tmp_path / 'archive.tar'
      subprocess.run(
        [
          str(output / 'bin/tar'),
          '-cf',
          str(archive),
          '-C',
          str(tmp_path),
          'payload.txt',
        ],
        check=True,
      )
      listing = subprocess.run(
        [str(output / 'bin/tar'), '-tf', str(archive)],
        capture_output=True,
        text=True,
        check=True,
      )
      assert 'payload.txt' in listing.stdout
      extracted = tmp_path / 'extracted'
      extracted.mkdir()
      subprocess.run(
        [str(output / 'bin/tar'), '-xf', str(archive), '-C', str(extracted)],
        check=True,
      )
      assert (extracted / 'payload.txt').read_text() == 'tar payload\n'
    elif name == 'which':
      run = subprocess.run(
        [str(output / 'bin/which'), 'sh'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert run.stdout.strip().endswith('/sh')
    elif name == 'xz':
      run = subprocess.run(
        [str(output / 'bin/xz'), '--version'],
        capture_output=True,
        text=True,
        check=False,
      )
      assert run.returncode == 0
      assert 'xz' in run.stdout.lower()
      compressed = subprocess.run(
        [str(output / 'bin/xz'), '-c'],
        input=b'hello xz\n',
        capture_output=True,
        check=True,
      )
      restored = subprocess.run(
        [str(output / 'bin/xz'), '-d', '-c'],
        input=compressed.stdout,
        capture_output=True,
        check=True,
      )
      assert restored.stdout == b'hello xz\n'
      static = Path(result.outputs['static'].path)
      assert (static / 'lib/liblzma.a').exists()
      assert not (output / 'lib/liblzma.a').exists()
    elif name == 'zlib':
      static = Path(result.outputs['static'].path)
      assert (static / 'lib/libz.a').exists()
      assert not (output / 'lib/libz.a').exists()
