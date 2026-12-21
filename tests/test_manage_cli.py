from __future__ import annotations

import base64
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import Map
from sods.lang.plan import PackagePlan
from sods.pkgs.buildsystems import trivial_build_system
from sods.pkgs.package import Package
from sods.profile.manifest import Manifest, ManifestEntry
from sods.profile.profile import ProfileManager, create_generation
from sods.store.nar import remove_path
from sods.store.store import LocalStore
from sods.subst.cache import LocalBinaryCache
from sods.subst.ed25519 import SigningKey


@pytest.fixture
def store(tmp_path: Path):
  with LocalStore(str(tmp_path / 'store'), tmp_path / 'db.sqlite') as instance:
    yield instance


def profile(
  store: LocalStore, tmp_path: Path
) -> tuple[ProfileManager, tuple[int, Path, StorePath]]:
  output = store.add_text_to_store('demo', b'demo')
  manifest = Manifest((ManifestEntry('demo', '1.0', Map([('out', str(output))])),))
  manager = ProfileManager(
    'test', state_dir=tmp_path / 'state', store_dir=store.store_dir
  )
  generation = create_generation(manager, store, manifest)
  return manager, generation


def base_arguments(tmp_path: Path) -> list[str]:
  return [
    '--store-dir',
    str(tmp_path / 'store'),
    '--db',
    str(tmp_path / 'db.sqlite'),
    '--state-dir',
    str(tmp_path / 'state'),
    '--profile',
    'test',
  ]


def test_describe(capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['describe', 'hello']) == 0
  assert 'Version: 2.12.3' in capsys.readouterr().out


def test_list_and_rollback(
  store: LocalStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  manager, first = profile(store, tmp_path)
  output = store.add_text_to_store('second', b'second')
  manifest = manager.current_manifest().add(
    ManifestEntry('second', '1.0', Map([('out', str(output))]))
  )
  second = create_generation(manager, store, manifest)

  assert main(['list-generations', *base_arguments(tmp_path)]) == 0
  listing = capsys.readouterr().out
  assert '* 2' in listing
  assert ' 1' in listing

  assert main(['roll-back', *base_arguments(tmp_path)]) == 0
  assert manager.current() == first
  assert manager.current() != second


def test_profile_commands_do_not_need_the_daemon(
  store: LocalStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  manager, first = profile(store, tmp_path)
  output = store.add_text_to_store('second', b'second')
  manifest = manager.current_manifest().add(
    ManifestEntry('second', '1.0', Map([('out', str(output))]))
  )
  create_generation(manager, store, manifest)
  arguments = [
    '--daemon-socket',
    str(tmp_path / 'missing.sock'),
    '--state-dir',
    str(tmp_path / 'state'),
    '--profile',
    'test',
  ]
  assert main(['list-generations', *arguments]) == 0
  assert '* 2' in capsys.readouterr().out
  assert main(['roll-back', *arguments]) == 0
  assert manager.current() == first


def test_delete_generations(
  store: LocalStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  manager, _ = profile(store, tmp_path)
  for name in ('second', 'third'):
    output = store.add_text_to_store(name, name.encode())
    manifest = manager.current_manifest().add(
      ManifestEntry(name, '1.0', Map([('out', str(output))]))
    )
    create_generation(manager, store, manifest)

  assert main(['delete-generations', *base_arguments(tmp_path), '2']) == 0
  assert 'deleted generation 2' in capsys.readouterr().out
  assert [number for number, _, _ in manager.generations()] == [1, 3]
  current = manager.current()
  assert current is not None
  assert current[0] == 3


def test_delete_generations_keeps_the_current(
  store: LocalStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  manager, generation = profile(store, tmp_path)
  assert (
    main(
      [
        'delete-generations',
        *base_arguments(tmp_path),
        str(generation[0]),
      ]
    )
    == 1
  )
  assert 'cannot delete the current generation' in capsys.readouterr().err
  assert manager.generations() == (generation,)


def test_delete_generations_keep_option(
  store: LocalStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  manager, _ = profile(store, tmp_path)
  for name in ('second', 'third'):
    output = store.add_text_to_store(name, name.encode())
    manifest = manager.current_manifest().add(
      ManifestEntry(name, '1.0', Map([('out', str(output))]))
    )
    create_generation(manager, store, manifest)

  assert main(['delete-generations', *base_arguments(tmp_path), '--keep', '2']) == 0
  assert [number for number, _, _ in manager.generations()] == [2, 3]
  assert main(['delete-generations', *base_arguments(tmp_path), '9']) == 1
  assert 'no such generation' in capsys.readouterr().err


def test_remove_creates_an_empty_generation(store: LocalStore, tmp_path: Path) -> None:
  manager, _ = profile(store, tmp_path)
  assert main(['remove', *base_arguments(tmp_path), 'demo']) == 0
  assert manager.current_manifest().entries == ()


def test_gc_uses_profile_roots(store: LocalStore, tmp_path: Path) -> None:
  manager, generation = profile(store, tmp_path)
  unreachable = store.add_text_to_store('unreachable', b'unreachable')
  assert main(['gc', *base_arguments(tmp_path)]) == 0
  assert not store.is_valid_path(unreachable)
  assert store.is_valid_path(generation[2])
  assert generation[2] in manager.roots()


def test_gc_all_removes_profile_generations(store: LocalStore, tmp_path: Path) -> None:
  manager, generation = profile(store, tmp_path)
  assert main(['gc', '--all', *base_arguments(tmp_path)]) == 0
  assert manager.generations() == ()
  assert not manager.profile_path.is_symlink()
  assert not store.is_valid_path(generation[2])


def test_size_and_graph(
  store: LocalStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
  path = store.add_text_to_store('sized', b'sized')
  info = store.query_path_info(path)
  assert info is not None

  assert main(['size', *base_arguments(tmp_path), str(path)]) == 0
  assert capsys.readouterr().out.strip() == str(info.nar_size)

  assert main(['graph', *base_arguments(tmp_path), str(path)]) == 0
  output = capsys.readouterr().out
  assert output.startswith('digraph sods {')
  assert str(path) in output


def test_substitute_command(tmp_path: Path) -> None:
  store_dir = tmp_path / 'store'
  cache_root = tmp_path / 'cache'
  key = SigningKey(b'\x07' * 32)
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as seed:
    path = seed.add_text_to_store('substituted', b'substituted')
    LocalBinaryCache(cache_root, signing_key=key, key_name='test').add(seed, path)
  remove_path(store_dir)

  public = base64.b64encode(key.public_key.data).decode('ascii')
  assert (
    main(
      [
        'substitute',
        '--store-dir',
        str(store_dir),
        '--db',
        str(tmp_path / 'target.sqlite'),
        str(path),
        '--url',
        cache_root.as_uri(),
        '--public-key',
        f'test:{public}',
      ]
    )
    == 0
  )
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    assert target.is_valid_path(StorePath.parse(str(path), target.store_dir))


def test_install_uses_a_substitute(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  package = Package(
    'daemon-trivial',
    '1.0',
    build_system=trivial_build_system,
    env=Map.of(SODS_TRIVIAL_TEXT=Text('cached')),
    impure_host_toolchain=True,
  )
  monkeypatch.setattr('sods.cli.manage.package_by_name', lambda name: package)
  store_dir = tmp_path / 'store'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as seed:
    plan = PackagePlan(seed)
    derivation = plan.derivation(package)
    output = plan.graph.output_paths(derivation)['out']
    root = Path(output.path)
    root.mkdir()
    (root / 'text').write_text('cached', encoding='utf-8')
    (root / 'marker').write_text('from-cache', encoding='utf-8')
    seed.register_paths([(output, frozenset())])
    LocalBinaryCache(tmp_path / 'cache').add(seed, output)
  remove_path(store_dir)

  assert (
    main(
      [
        'install',
        '--store-dir',
        str(store_dir),
        '--db',
        str(tmp_path / 'target.sqlite'),
        '--state-dir',
        str(tmp_path / 'state'),
        '--profile',
        'demo',
        '--substitute-url',
        (tmp_path / 'cache').as_uri(),
        '--allow-unsigned',
        'daemon-trivial',
      ]
    )
    == 0
  )
  assert 'generation 1' in capsys.readouterr().out
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    manager = ProfileManager(
      'demo', state_dir=tmp_path / 'state', store_dir=target.store_dir
    )
    current = manager.current()
    assert current is not None
    profile = Path(current[2].path)
    assert (profile / 'marker').read_text() == 'from-cache'
    assert target.is_valid_path(output)


def test_install_from_cache_does_not_fetch_sources(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  from sods.core.hashing import sha256
  from sods.pkgs.origin import Origin

  origin = Origin(
    'demo-source.tar.gz',
    sha256(b'source-archive'),
    url='https://invalid.example/demo-source.tar.gz',
  )
  package = Package(
    'cached-source',
    '1.0',
    source=origin,
    build_system=trivial_build_system,
    env=Map.of(SODS_TRIVIAL_TEXT=Text('cached')),
    impure_host_toolchain=True,
  )
  monkeypatch.setattr('sods.cli.manage.package_by_name', lambda name: package)
  store_dir = tmp_path / 'store'
  with LocalStore(str(store_dir), tmp_path / 'seed.sqlite') as seed:
    plan = PackagePlan(seed, fetch_origins=False)
    derivation = plan.derivation(package)
    output = plan.graph.output_paths(derivation)['out']
    root = Path(output.path)
    root.mkdir()
    (root / 'marker').write_text('from-cache', encoding='utf-8')
    seed.register_paths([(output, frozenset())])
    LocalBinaryCache(tmp_path / 'cache').add(seed, output)
  remove_path(store_dir)

  assert (
    main(
      [
        'install',
        '--store-dir',
        str(store_dir),
        '--db',
        str(tmp_path / 'target.sqlite'),
        '--state-dir',
        str(tmp_path / 'state'),
        '--profile',
        'demo',
        '--substitute-url',
        (tmp_path / 'cache').as_uri(),
        '--allow-unsigned',
        'cached-source',
      ]
    )
    == 0
  )
  assert 'generation 1' in capsys.readouterr().out
  with LocalStore(str(store_dir), tmp_path / 'target.sqlite') as target:
    assert target.is_valid_path(output)
    assert not target.is_valid_path(origin.store_path(target.store_dir))
