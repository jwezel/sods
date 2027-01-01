from __future__ import annotations

import hashlib
import lzma
import os
import shutil
import subprocess
import tarfile
import zipfile
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

from sods.core.hashing import Hash, HashAlgorithm, sha256
from sods.lang.plan import ensure_origin
from sods.pkgs.errors import OriginError
from sods.pkgs.origin import origin
from sods.store.nar import dump_path
from sods.store.store import LocalStore


@pytest.fixture
def store(tmp_path: Path) -> Iterator[LocalStore]:
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def test_origin_hash_mismatch_is_an_origin_error(
  store: LocalStore, tmp_path: Path
) -> None:
  source = tmp_path / 'payload'
  source.write_bytes(b'payload')
  value = origin(
    'bad-hash-1.0',
    sha256(b'other'),
    method='local',
    path=source,
  )
  with pytest.raises(OriginError, match='hash mismatch'):
    ensure_origin(store, value)


def test_origin_supports_sha512_flat_hashes(store: LocalStore, tmp_path: Path) -> None:
  payload = b'sha512 payload\n'
  source = tmp_path / 'payload'
  source.write_bytes(payload)
  digest = Hash(HashAlgorithm.SHA512, hashlib.sha512(payload).digest())
  value = origin(
    'sha512-demo-1.0',
    digest,
    method='local',
    path=source,
  )
  path = ensure_origin(store, value)
  assert path == value.store_path(store.store_dir)
  assert store.is_valid_path(path)


def test_origin_supports_sha1_flat_hashes(store: LocalStore, tmp_path: Path) -> None:
  payload = b'sha1 payload\n'
  source = tmp_path / 'payload'
  source.write_bytes(payload)
  digest = Hash(HashAlgorithm.SHA1, hashlib.sha1(payload).digest())
  value = origin(
    'sha1-demo-1.0',
    digest,
    method='local',
    path=source,
  )
  path = ensure_origin(store, value)
  assert path == value.store_path(store.store_dir)
  assert store.is_valid_path(path)


def test_missing_local_source_is_an_origin_error(
  store: LocalStore, tmp_path: Path
) -> None:
  value = origin(
    'missing-source-1.0',
    sha256(b'x'),
    method='local',
    path=tmp_path / 'missing',
  )
  with pytest.raises(OriginError, match='cannot read source'):
    ensure_origin(store, value)


def test_relative_local_origin_resolves_against_repository_root(
  store: LocalStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''Built-in patch paths resolve when the build runs outside the checkout.'''
  relative = 'src/sods/pkgs/patches/readline-8.2/readline82-001'
  payload = (Path(__file__).resolve().parents[2] / relative).read_bytes()
  value = origin(
    'readline82-001',
    sha256(payload),
    method='local',
    path=relative,
  )
  monkeypatch.chdir(tmp_path)
  path = ensure_origin(store, value)
  assert Path(path.path).read_bytes() == payload


def test_relative_local_origin_resolves_from_installed_package(
  store: LocalStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''Built-in patch paths resolve from the installed package layout too.'''
  relative = 'src/sods/pkgs/patches/readline-8.2/readline82-001'
  payload = (Path(__file__).resolve().parents[2] / relative).read_bytes()
  monkeypatch.setattr('sods.lang.plan._REPOSITORY_ROOT', tmp_path / 'checkout')
  value = origin(
    'readline82-001',
    sha256(payload),
    method='local',
    path=relative,
  )
  monkeypatch.chdir(tmp_path)
  path = ensure_origin(store, value)
  assert Path(path.path).read_bytes() == payload


def test_relative_local_origin_stays_relative_to_the_working_directory(
  store: LocalStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  '''A user file in the working directory wins over a repository path.'''
  monkeypatch.chdir(tmp_path)
  payload = b'local user patch\n'
  (tmp_path / 'src').mkdir()
  (tmp_path / 'src' / 'local.patch').write_bytes(payload)
  value = origin(
    'local-patch-1.0',
    sha256(payload),
    method='local',
    path='src/local.patch',
  )
  path = ensure_origin(store, value)
  assert Path(path.path).read_bytes() == payload


def test_origin_falls_back_to_a_substitute_nar(
  store: LocalStore, tmp_path: Path
) -> None:
  payload = b'substitute payload\n'
  payload_file = tmp_path / 'payload'
  payload_file.write_bytes(payload)
  nar_file = tmp_path / 'payload.nar.lz'
  nar_file.write_bytes(lzma.compress(dump_path(payload_file), format=lzma.FORMAT_ALONE))
  value = origin(
    'nar-demo-1.0',
    sha256(payload),
    url='file:///definitely/not/here',
    nar_urls=(f'file://{nar_file}',),
  )
  path = ensure_origin(store, value)
  assert store.is_valid_path(path)
  assert Path(path.path).read_bytes() == payload


def test_recursive_archive_origin_unpacks_and_strips_the_root(
  store: LocalStore, tmp_path: Path
) -> None:
  archive = tmp_path / 'source'
  with zipfile.ZipFile(archive, 'w') as bundle:
    bundle.writestr('fonts/file.txt', 'archive payload\n')
  expected = tmp_path / 'expected'
  expected.mkdir()
  (expected / 'file.txt').write_text('archive payload\n', encoding='utf-8')
  value = origin(
    'source',
    sha256(dump_path(expected)),
    url=archive.as_uri(),
    recursive=True,
    directory=True,
  )
  path = ensure_origin(store, value)
  assert (Path(path.path) / 'file.txt').read_text() == 'archive payload\n'


def test_recursive_tar_archive_origin_unpacks_and_strips_the_root(
  store: LocalStore, tmp_path: Path
) -> None:
  tree = tmp_path / 'demo-1.0'
  tree.mkdir()
  (tree / 'README').write_text('demo\n', encoding='utf-8')
  archive = tmp_path / 'source.tar.gz'
  with tarfile.open(archive, 'w:gz') as bundle:
    bundle.add(tree, arcname='demo-1.0')
  expected = tmp_path / 'expected'
  expected.mkdir()
  (expected / 'README').write_text('demo\n', encoding='utf-8')
  value = origin(
    'source',
    sha256(dump_path(expected)),
    url=archive.as_uri(),
    recursive=True,
    directory=True,
  )
  path = ensure_origin(store, value)
  assert (Path(path.path) / 'README').read_text() == 'demo\n'


def test_recursive_tar_archive_preserves_symlink_targets(
  store: LocalStore, tmp_path: Path
) -> None:
  tree = tmp_path / 'demo-1.0'
  (tree / 'tests' / 'expired').mkdir(parents=True)
  (tree / 'tests' / 'client').symlink_to('../expired/ca/')
  archive = tmp_path / 'source.tar.gz'
  with tarfile.open(archive, 'w:gz') as bundle:
    bundle.add(tree, arcname='demo-1.0')
  expected = tmp_path / 'expected'
  (expected / 'tests' / 'expired').mkdir(parents=True)
  (expected / 'tests' / 'client').symlink_to('../expired/ca/')
  value = origin(
    'source',
    sha256(dump_path(expected)),
    url=archive.as_uri(),
    recursive=True,
    directory=True,
  )
  path = ensure_origin(store, value)
  assert os.readlink(Path(path.path) / 'tests' / 'client') == '../expired/ca/'


def test_recursive_origin_falls_back_to_a_substitute_nar(
  store: LocalStore, tmp_path: Path
) -> None:
  tree = tmp_path / 'tree'
  tree.mkdir()
  (tree / 'file.txt').write_text('nar tree\n', encoding='utf-8')
  nar_file = tmp_path / 'tree.nar.lz'
  nar_file.write_bytes(lzma.compress(dump_path(tree), format=lzma.FORMAT_ALONE))
  value = origin(
    'nar-tree-1.0',
    sha256(dump_path(tree)),
    url='file:///definitely/not/here',
    nar_urls=(f'file://{nar_file}',),
    recursive=True,
    directory=True,
  )
  path = ensure_origin(store, value)
  assert store.is_valid_path(path)
  assert (Path(path.path) / 'file.txt').read_text() == 'nar tree\n'


def test_origin_fetch_failure_is_an_origin_error(store: LocalStore) -> None:
  value = origin(
    'bad-url-1.0',
    sha256(b'x'),
    url='file:///definitely/not/here',
  )
  with pytest.raises(OriginError, match='cannot fetch'):
    ensure_origin(store, value)


def test_origin_fetch_sends_a_user_agent(
  store: LocalStore, monkeypatch: pytest.MonkeyPatch
) -> None:
  payload = b'payload\n'
  requests: list[Any] = []

  def fake_urlopen(request: Any, timeout: int) -> Any:
    requests.append(request)
    assert timeout == 120
    return BytesIO(payload)

  monkeypatch.setattr('sods.lang.plan.urllib.request.urlopen', fake_urlopen)
  value = origin(
    'user-agent-1.0',
    sha256(payload),
    url='https://example.test/source.tar.gz',
  )
  path = ensure_origin(store, value)
  assert store.is_valid_path(path)
  assert requests[0].get_header('User-agent') == 'sods/0.2'


@pytest.mark.skipif(shutil.which('git') is None, reason='git is required')
def test_origin_git_fetch_includes_submodules(
  store: LocalStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  monkeypatch.setenv('GIT_CONFIG_COUNT', '1')
  monkeypatch.setenv('GIT_CONFIG_KEY_0', 'protocol.file.allow')
  monkeypatch.setenv('GIT_CONFIG_VALUE_0', 'always')
  sub = tmp_path / 'sub'
  sub.mkdir()
  subprocess.run(['git', 'init', '--quiet', str(sub)], check=True)
  subprocess.run(
    ['git', '-C', str(sub), 'config', 'user.email', 'test@example.test'],
    check=True,
  )
  subprocess.run(['git', '-C', str(sub), 'config', 'user.name', 'Test'], check=True)
  (sub / 'README').write_text('sub\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(sub), 'add', 'README'], check=True)
  subprocess.run(['git', '-C', str(sub), 'commit', '--quiet', '-m', 'sub'], check=True)
  superproject = tmp_path / 'super'
  superproject.mkdir()
  subprocess.run(['git', 'init', '--quiet', str(superproject)], check=True)
  subprocess.run(
    ['git', '-C', str(superproject), 'config', 'user.email', 'test@example.test'],
    check=True,
  )
  subprocess.run(
    ['git', '-C', str(superproject), 'config', 'user.name', 'Test'], check=True
  )
  (superproject / 'MAIN').write_text('main\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(superproject), 'add', 'MAIN'], check=True)
  subprocess.run(
    [
      'git',
      '-C',
      str(superproject),
      'submodule',
      'add',
      '--quiet',
      str(sub),
      'modules/sub',
    ],
    check=True,
  )
  subprocess.run(
    [
      'git',
      '-C',
      str(superproject),
      'commit',
      '--quiet',
      '-m',
      'initial',
    ],
    check=True,
  )
  commit = subprocess.run(
    ['git', '-C', str(superproject), 'rev-parse', 'HEAD'],
    check=True,
    capture_output=True,
    text=True,
  ).stdout.strip()
  expected = tmp_path / 'expected'
  shutil.copytree(superproject, expected, ignore=shutil.ignore_patterns('.git'))
  value = origin(
    'git-submodules',
    sha256(dump_path(expected)),
    url=str(superproject),
    method='git-fetch',
    recursive=True,
    directory=True,
    commit=commit,
    submodules=True,
  )
  path = ensure_origin(store, value)
  assert (Path(path.path) / 'modules' / 'sub' / 'README').read_text() == 'sub\n'
  assert not any(item.name == '.git' for item in Path(path.path).rglob('*'))


@pytest.mark.skipif(shutil.which('git') is None, reason='git is required')
def test_origin_git_fetch_checks_out_a_remote_branch_ref(
  store: LocalStore, tmp_path: Path
) -> None:
  repo = tmp_path / 'repo'
  repo.mkdir()
  subprocess.run(
    ['git', 'init', '--quiet', '--initial-branch', 'main', str(repo)], check=True
  )
  subprocess.run(
    ['git', '-C', str(repo), 'config', 'user.email', 'test@example.test'],
    check=True,
  )
  subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
  (repo / 'MAIN').write_text('main\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', 'MAIN'], check=True)
  subprocess.run(
    ['git', '-C', str(repo), 'commit', '--quiet', '-m', 'main'], check=True
  )
  subprocess.run(
    ['git', '-C', str(repo), 'checkout', '--quiet', '-b', 'release-1'], check=True
  )
  (repo / 'RELEASE').write_text('release\n', encoding='utf-8')
  subprocess.run(['git', '-C', str(repo), 'add', 'RELEASE'], check=True)
  subprocess.run(
    ['git', '-C', str(repo), 'commit', '--quiet', '-m', 'release'], check=True
  )
  subprocess.run(['git', '-C', str(repo), 'checkout', '--quiet', 'main'], check=True)
  expected = tmp_path / 'expected'
  expected.mkdir()
  (expected / 'MAIN').write_text('main\n', encoding='utf-8')
  (expected / 'RELEASE').write_text('release\n', encoding='utf-8')
  value = origin(
    'git-branch-ref',
    sha256(dump_path(expected)),
    url=str(repo),
    method='git-fetch',
    recursive=True,
    directory=True,
    commit='refs/heads/release-1',
  )
  path = ensure_origin(store, value)
  assert (Path(path.path) / 'RELEASE').read_text() == 'release\n'


def test_origin_git_failure_is_an_origin_error(store: LocalStore) -> None:
  value = origin(
    'bad-git-1.0',
    sha256(b'x'),
    url='file:///definitely/not/here',
    method='git-fetch',
    recursive=True,
    directory=True,
  )
  with pytest.raises(OriginError, match='git fetch failed'):
    ensure_origin(store, value)


def test_recursive_origin_with_references_fails_cleanly(
  store: LocalStore, tmp_path: Path
) -> None:
  dependency = store.add_text_to_store('dependency', b'dependency')
  source = tmp_path / 'source'
  source.mkdir()
  (source / 'file').write_text(str(dependency))
  value = origin(
    'ref-source-1.0',
    sha256(dump_path(source)),
    method='local',
    path=source,
    recursive=True,
    directory=True,
  )
  with pytest.raises(OriginError, match='cannot add source'):
    ensure_origin(store, value)
