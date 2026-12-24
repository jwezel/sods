from __future__ import annotations

from pathlib import Path

from sods.core.storepath import StorePath
from sods.store.refs import scan_references


def test_scan_finds_hash_parts_in_file_contents(tmp_path: Path) -> None:
  dependency = StorePath('0' * 32, 'dependency')
  other = StorePath('1' * 32, 'other')
  tree = tmp_path / 'tree'
  tree.mkdir()
  (tree / 'a').write_bytes(b'prefix ' + dependency.hash_part.encode() + b' suffix')
  (tree / 'sub').mkdir()
  (tree / 'sub' / 'b').write_bytes(b'nothing here')

  assert scan_references(tree, [dependency, other]) == frozenset({dependency})


def test_scan_finds_hash_part_inside_longer_base32_run(tmp_path: Path) -> None:
  dependency = StorePath('0' * 32, 'dependency')
  file = tmp_path / 'file'
  file.write_bytes(
    b'\x00' + b'1' * 5 + dependency.hash_part.encode() + b'2' * 5 + b' '
  )
  assert scan_references(file, [dependency]) == frozenset({dependency})


def test_scan_reads_symlink_targets(tmp_path: Path) -> None:
  dependency = StorePath('0' * 32, 'dependency')
  link = tmp_path / 'link'
  link.symlink_to(f'/prefix/{dependency}')
  assert scan_references(link, [dependency]) == frozenset({dependency})


def test_scan_does_not_follow_symlinked_files(tmp_path: Path) -> None:
  dependency = StorePath('0' * 32, 'dependency')
  target = tmp_path / 'target'
  target.write_bytes(dependency.hash_part.encode())
  link = tmp_path / 'link'
  link.symlink_to(target)

  assert scan_references(link, [dependency]) == frozenset()


def test_exclude_removes_self_matches(tmp_path: Path) -> None:
  dependency = StorePath('0' * 32, 'dependency')
  file = tmp_path / 'file'
  file.write_bytes(dependency.hash_part.encode())
  assert scan_references(file, [dependency], exclude=dependency) == frozenset()
