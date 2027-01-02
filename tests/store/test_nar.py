from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from sods.store.errors import NarError
from sods.store.nar import (
  MAGIC,
  NarDirectory,
  NarEntry,
  NarRegular,
  NarSymlink,
  dump_node,
  dump_path,
  dump_string,
  parse_nar,
  restore_node,
)


def s(value: bytes) -> bytes:
  '''Reference encoding of one NAR string: uint64-le length, data, padding.'''
  return len(value).to_bytes(8, 'little') + value + b'\0' * (-len(value) % 8)


def regular_node(contents: bytes) -> bytes:
  return s(b'(') + s(b'type') + s(b'regular') + s(b'contents') + s(contents) + s(b')')


def directory_node(entries: list[tuple[bytes, bytes]]) -> bytes:
  parts = [s(b'('), s(b'type'), s(b'directory')]
  for name, node in entries:
    parts.extend([s(b'entry'), s(b'('), s(b'name'), s(name), s(b'node'), node, s(b')')])
  parts.append(s(b')'))
  return b''.join(parts)


def test_dump_string_matches_the_nar_layout() -> None:
  expected = (
    s(MAGIC) + s(b'(') + s(b'type') + s(b'regular') + s(b'contents') + s(b'') + s(b')')
  )
  assert dump_string(b'') == expected


def test_executable_marker_is_present_only_for_executables() -> None:
  plain = dump_node(NarRegular(b'x'))
  executable = dump_node(NarRegular(b'x', True))
  assert s(b'executable') not in plain
  assert s(b'executable') in executable


def test_tree_round_trip(tmp_path: Path) -> None:
  source = tmp_path / 'tree'
  source.mkdir()
  (source / 'file').write_bytes(b'hello')
  (source / 'sub').mkdir()
  (source / 'sub' / 'nested').write_bytes(b'nested')
  (source / 'link').symlink_to('file')
  runnable = source / 'run'
  runnable.write_bytes(b'#!/bin/sh\n')
  runnable.chmod(0o755)

  nar = dump_path(source)
  node = parse_nar(nar)
  assert dump_node(node) == nar

  destination = tmp_path / 'restored'
  restore_node(node, destination)
  assert (destination / 'file').read_bytes() == b'hello'
  assert (destination / 'sub' / 'nested').read_bytes() == b'nested'
  assert os.readlink(destination / 'link') == 'file'
  assert (destination / 'run').stat().st_mode & stat.S_IXUSR
  assert dump_path(destination) == nar


def test_read_only_restore(tmp_path: Path) -> None:
  node = NarDirectory((NarEntry('file', NarRegular(b'x')),))
  destination = tmp_path / 'readonly'
  restore_node(node, destination, read_only=True)
  assert stat.S_IMODE(destination.stat().st_mode) == 0o555
  assert stat.S_IMODE((destination / 'file').stat().st_mode) == 0o444


def test_restore_uses_canonical_modification_times(tmp_path: Path) -> None:
  # Store objects carry a fixed old mtime so sources do not look newer than
  # generated files; it must be at least 1980-01-01 for ZIP writers.
  node = NarDirectory(
    (
      NarEntry('file', NarRegular(b'x')),
      NarEntry('sub', NarDirectory((NarEntry('nested', NarRegular(b'y')),))),
    )
  )
  destination = tmp_path / 'normalized'
  restore_node(node, destination)
  paths = (
    destination,
    destination / 'file',
    destination / 'sub',
    destination / 'sub' / 'nested',
  )
  assert {path.stat().st_mtime for path in paths} == {315532800}


def test_parse_rejects_bad_magic() -> None:
  with pytest.raises(NarError):
    parse_nar(s(b'not-a-nar'))


def test_parse_rejects_non_zero_padding() -> None:
  data = bytearray(dump_string(b''))
  data[21] = 1  # first padding byte after the 13-byte magic
  with pytest.raises(NarError):
    parse_nar(bytes(data))


def test_parse_rejects_trailing_data() -> None:
  with pytest.raises(NarError):
    parse_nar(dump_string(b'') + b'x')


def test_unsorted_directories_are_canonicalised() -> None:
  node = NarDirectory((NarEntry('b', NarRegular(b'')), NarEntry('a', NarRegular(b''))))
  assert [entry.name for entry in node.entries] == ['a', 'b']


def test_parsing_an_unsorted_archive_canonicalises_it() -> None:
  raw = s(MAGIC) + directory_node(
    [(b'b', regular_node(b'')), (b'a', regular_node(b''))]
  )
  parsed = parse_nar(raw)
  assert isinstance(parsed, NarDirectory)
  assert [entry.name for entry in parsed.entries] == ['a', 'b']

  canonical = s(MAGIC) + directory_node(
    [(b'a', regular_node(b'')), (b'b', regular_node(b''))]
  )
  assert dump_node(parsed) == canonical
  assert dump_node(parsed) != raw


def test_duplicate_directory_entries_are_rejected() -> None:
  with pytest.raises(NarError):
    NarDirectory((NarEntry('a', NarRegular(b'')), NarEntry('a', NarRegular(b''))))


def test_restore_rejects_unsafe_entry_names(tmp_path: Path) -> None:
  node = NarDirectory((NarEntry('../escape', NarRegular(b'')),))
  with pytest.raises(NarError):
    restore_node(node, tmp_path / 'bad')


def test_unsupported_files_are_rejected(tmp_path: Path) -> None:
  fifo = tmp_path / 'fifo'
  os.mkfifo(fifo)
  with pytest.raises(NarError):
    dump_path(fifo)
