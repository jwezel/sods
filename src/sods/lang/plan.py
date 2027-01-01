'''Turn package values into derivations.

This is the effectful edge of the package layer: it fetches origins, builds
input packages recursively, and assembles a derivation.  Package definitions
themselves remain pure.
'''

from __future__ import annotations

import lzma
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from collections.abc import Iterable, Mapping
from pathlib import Path, PurePosixPath

from sods.core.hashing import Hash, hash_data, sha256
from sods.core.storepath import StorePath
from sods.core.text import Text
from sods.core.values import Map
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.drv.output import Output, OutputKind
from sods.engine.build import BuildEngine, BuildResult
from sods.pkgs.errors import OriginError, PackageError
from sods.pkgs.origin import Origin
from sods.pkgs.package import Package
from sods.pkgs.phases import Copy, Phase, Phases, Run, Shell, Step
from sods.store.errors import StoreError
from sods.store.nar import dump_path, parse_nar, restore_node
from sods.store.store import Store

_USER_AGENT = 'sods/0.2'

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def _local_origin_path(path: Path | str) -> Path:
  '''Resolve a local origin path, falling back to the repository root.

  Built-in recipes name their patch files relative to the repository root
  (``src/sods/pkgs/patches/...``), which breaks when the build runs from any
  other directory.  Installed wheels place the same files under the ``sods``
  package (``sods/pkgs/patches/...``), so try the package root as well.  User
  origins stay relative to the working directory; the fallback candidates are
  only tried when the path does not exist there.
  '''
  candidate = Path(path)
  if candidate.is_absolute() or candidate.exists():
    return candidate
  candidates = [_REPOSITORY_ROOT / candidate]
  if candidate.parts[:2] == ('src', 'sods'):
    candidates.append(_PACKAGE_ROOT.joinpath(*candidate.parts[2:]))
  for fallback in candidates:
    if fallback.exists():
      return fallback
  return candidate


def _extract_zip(archive: Path, destination: Path) -> None:
  '''Extract a zip archive, preserving executable bits and symlinks.'''
  with zipfile.ZipFile(archive) as bundle:
    for info in bundle.infolist():
      name = PurePosixPath(info.filename)
      if name.is_absolute() or '..' in name.parts:
        raise OriginError(f'invalid archive member: {info.filename!r}')
      if not name.parts:
        continue
      target = destination.joinpath(*name.parts)
      if info.is_dir():
        target.mkdir(parents=True, exist_ok=True)
        continue
      target.parent.mkdir(parents=True, exist_ok=True)
      mode = info.external_attr >> 16
      if stat.S_ISLNK(mode):
        target.symlink_to(bundle.read(info).decode('utf-8'))
        continue
      with bundle.open(info) as source, target.open('wb') as output:
        shutil.copyfileobj(source, output)
      permissions = stat.S_IMODE(mode)
      if permissions:
        target.chmod(permissions)


def _validate_tar_linkname(member_name: str, linkname: str) -> None:
  '''Reject links that leave the unpacked tree without rewriting them.'''
  if linkname.startswith('/'):
    raise OriginError(f'invalid archive member: {member_name!r}')
  resolved = posixpath.normpath(
    posixpath.join(posixpath.dirname(member_name), linkname)
  )
  if resolved == '..' or resolved.startswith('../'):
    raise OriginError(f'invalid archive member: {member_name!r}')


def _extract_tar(archive: Path, destination: Path) -> None:
  '''Extract a tar archive, preserving executable bits and symlinks.

  Python's ``data`` filter normalizes link targets with ``normpath``, which
  drops trailing slashes and changes the NAR hash of the unpacked tree.
  '''
  with tarfile.open(archive, 'r:*') as bundle:
    for member in bundle:
      if member.isdev():
        raise OriginError(f'invalid archive member: {member.name!r}')
      name = PurePosixPath(member.name)
      if name.is_absolute() or '..' in name.parts:
        raise OriginError(f'invalid archive member: {member.name!r}')
      parts = tuple(part for part in name.parts if part not in ('', '.'))
      if not parts:
        continue
      target = destination.joinpath(*parts)
      if member.isdir():
        target.mkdir(parents=True, exist_ok=True)
        continue
      target.parent.mkdir(parents=True, exist_ok=True)
      if member.islnk() or member.issym():
        _validate_tar_linkname(member.name, member.linkname)
      if target.is_symlink():
        target.unlink()
      if member.issym():
        target.symlink_to(member.linkname)
        continue
      if member.islnk():
        link = PurePosixPath(member.linkname)
        source = destination.joinpath(
          *[part for part in link.parts if part not in ('', '.')]
        )
        target.hardlink_to(source)
        continue
      if not member.isfile():
        continue
      source = bundle.extractfile(member)
      if source is None:
        continue
      with source, target.open('wb') as output:
        shutil.copyfileobj(source, output)
      permissions = stat.S_IMODE(member.mode)
      if permissions:
        target.chmod(permissions)


def _unpack_archive(archive: Path, destination: Path) -> None:
  '''Extract a source archive into ``destination``.'''
  try:
    if zipfile.is_zipfile(archive):
      _extract_zip(archive, destination)
    else:
      _extract_tar(archive, destination)
  except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as error:
    raise OriginError(f'cannot unpack {archive.name}: {error}') from error


def _strip_single_root(directory: Path) -> Path:
  '''Return the sole top-level directory, as fetchzip strips it.'''
  entries = list(directory.iterdir())
  if len(entries) == 1 and entries[0].is_dir() and not entries[0].is_symlink():
    return entries[0]
  return directory


def _update_git_submodules(checkout: Path) -> None:
  '''Fetch and check out git submodules, matching Nix's shallow update.'''
  command = [
    'git',
    '-C',
    str(checkout),
    'submodule',
    'update',
    '--init',
    '--recursive',
    '--checkout',
    '--depth',
    '1',
  ]
  try:
    subprocess.run(command, check=True, capture_output=True)
  except subprocess.CalledProcessError:
    command.remove('--depth')
    command.remove('1')
    subprocess.run(command, check=True, capture_output=True)


def _checkout_git_commit(source: Path, commit: str) -> None:
  '''Check out ``commit`` from a fresh clone, fetching a remote ref if needed.

  ``git clone`` creates local branches only for the default branch, so a
  Nixpkgs ``rev`` that names a remote branch (``refs/heads/release-x``)
  cannot be resolved by ``git checkout`` even though the objects were cloned.
  Fetch the ref explicitly and check out ``FETCH_HEAD``.  A ref that vanished
  upstream (for example a deleted tag) then fails with git's clear
  ``couldn't find remote ref`` message instead of a pathspec error.
  '''
  checkout = ['git', '-C', str(source), 'checkout', '--quiet', commit]
  failed = subprocess.run(checkout, capture_output=True)
  if failed.returncode == 0:
    return
  fetch = ['git', '-C', str(source), 'fetch', '--quiet', 'origin', commit]
  fetched = subprocess.run(fetch, capture_output=True)
  if fetched.returncode != 0:
    raise subprocess.CalledProcessError(
      fetched.returncode, fetch, fetched.stdout, fetched.stderr
    )
  subprocess.run(
    ['git', '-C', str(source), 'checkout', '--quiet', 'FETCH_HEAD'],
    check=True,
    capture_output=True,
  )


def ensure_origin(store: Store, origin: Origin) -> StorePath:
  '''Fetch and verify an origin, returning its fixed-output store path.'''
  path = origin.store_path(store.store_dir)
  if store.is_valid_path(path):
    return path
  temporary: Path | None = None
  try:
    if origin.path is not None:
      source = _local_origin_path(origin.path)
    elif origin.method == 'url-fetch':
      endpoints = origin.endpoints()
      if not endpoints:
        raise OriginError(f'{origin.name}: missing URL')
      temporary = Path(tempfile.mkdtemp(prefix='sods-origin-'))
      source = temporary / origin.name
      failures: list[str] = []
      fetched = False
      # Guix's substitute servers publish store NARs even when the original
      # upstream host (often alpha.gnu.org) is down.  Each NAR is an lzip
      # stream containing a serialized file or directory.  Prefer it when an
      # origin advertises one, then fall back to the direct mirrors.
      for endpoint in origin.nar_urls:
        try:
          request = urllib.request.Request(
            endpoint, headers={'User-Agent': _USER_AGENT}
          )
          with urllib.request.urlopen(request, timeout=120) as response:
            payload = response.read()
          node = parse_nar(lzma.decompress(payload))
          restore_node(node, source)
          fetched = True
          break
        except (OSError, ValueError, lzma.LZMAError) as error:
          failures.append(f'{endpoint} (nar): {error}')
      if not fetched:
        for endpoint in endpoints:
          for attempt in range(3):
            try:
              request = urllib.request.Request(
                endpoint, headers={'User-Agent': _USER_AGENT}
              )
              with urllib.request.urlopen(request, timeout=120) as response:
                source.write_bytes(response.read())
              fetched = True
              break
            except (OSError, ValueError) as error:
              if attempt == 2:
                failures.append(f'{endpoint}: {error}')
              else:
                time.sleep(1)
          if fetched:
            break
      if not fetched:
        raise OriginError(
          f'{origin.name}: cannot fetch any mirror: ' + '; '.join(failures)
        )
      if origin.executable:
        source.chmod(0o755)
      if origin.recursive and origin.directory and not source.is_dir():
        unpacked = temporary / 'unpacked'
        unpacked.mkdir()
        _unpack_archive(source, unpacked)
        source = _strip_single_root(unpacked)
    elif origin.method == 'git-fetch':
      if origin.url is None:
        raise OriginError(f'{origin.name}: missing URL')
      temporary = Path(tempfile.mkdtemp(prefix='sods-origin-'))
      source = temporary / 'checkout'
      try:
        subprocess.run(
          ['git', 'clone', '--quiet', origin.url, str(source)],
          check=True,
          capture_output=True,
        )
        if origin.commit is not None:
          _checkout_git_commit(source, origin.commit)
        if origin.submodules:
          _update_git_submodules(source)
      except FileNotFoundError as error:
        raise OriginError(f'{origin.name}: git is not installed') from error
      except subprocess.CalledProcessError as error:
        detail = error.stderr.decode('utf-8', 'replace').strip()
        raise OriginError(
          f'{origin.name}: git fetch failed: {detail or error.returncode}'
        ) from error
      except OSError as error:
        raise OriginError(f'{origin.name}: cannot run git: {error}') from error
      for dotgit in sorted(source.rglob('.git'), reverse=True):
        if dotgit.is_dir() and not dotgit.is_symlink():
          shutil.rmtree(dotgit)
        else:
          dotgit.unlink()
    else:
      raise OriginError(f'{origin.name}: unsupported method {origin.method}')

    try:
      payload = dump_path(source) if origin.recursive else Path(source).read_bytes()
      actual = hash_data(payload, origin.sha256.algorithm)
    except (OSError, ValueError) as error:
      raise OriginError(f'{origin.name}: cannot read source: {error}') from error
    if actual != origin.sha256:
      raise OriginError(
        f'{origin.name}: hash mismatch: got {actual.base32()}, '
        f'expected {origin.sha256.base32()}'
      )
    try:
      added = store.add_path_to_store(
        origin.name,
        Path(source),
        recursive=origin.recursive,
        references=frozenset() if origin.recursive else None,
        content_hash=actual,
      )
    except (StoreError, OSError, ValueError) as error:
      raise OriginError(f'{origin.name}: cannot add source: {error}') from error
    if added != path:
      raise OriginError(f'{origin.name}: store path {added} is not {path}')
    return path
  finally:
    if temporary is not None:
      shutil.rmtree(temporary, ignore_errors=True)


_INPUT_PLACEHOLDER = re.compile(r'@INPUT:([^@]+)@')


def _expand_inputs(text: Text, inputs: Mapping[str, StorePath]) -> Text:
  '''Replace ``@INPUT:<name>@`` placeholders with input store paths.

  Package definitions are pure, so a recipe cannot interpolate the store path
  of a dependency when it is evaluated.  Flags and build scripts write
  ``@INPUT:<name>@`` instead, using the dependency names that ``SODS_INPUTS``
  exposes (``<name>``, ``<store-name>`` and, for extra outputs,
  ``<name>-<output>``); the planner substitutes the planned path and adds it
  to the value's references so the derivation depends on the input.
  '''
  if '@INPUT:' not in text.value:
    return text
  context: set[StorePath] = set(text.context)

  def replace(match: re.Match[str]) -> str:
    key = match.group(1)
    path = inputs.get(key)
    if path is None:
      raise PackageError(f'unknown input in @INPUT placeholder: {key}')
    context.add(path)
    return path.path

  return Text(_INPUT_PLACEHOLDER.sub(replace, text.value), frozenset(context))


def _flags_text(flags: Iterable[Text], inputs: Mapping[str, StorePath]) -> Text:
  expanded = tuple(_expand_inputs(flag, inputs) for flag in flags)
  values = tuple(flag.value for flag in expanded)
  context: set[StorePath] = set()
  for flag in expanded:
    context.update(flag.context)
  return Text('\n'.join(values), frozenset(context))


def _step_script(step: Step) -> str:
  if isinstance(step, Shell):
    return step.script.value
  if isinstance(step, Run):
    return ' '.join(
      [shlex.quote(step.program.value)]
      + [shlex.quote(argument.value) for argument in step.args]
    )
  if isinstance(step, Copy):
    target = shlex.quote(step.destination.value)
    source = shlex.quote(step.source.value)
    copy = 'cp -a' if step.recursive else 'cp'
    return f'mkdir -p "$(dirname {target})"\n{copy} {source} {target}'
  raise PackageError(f'unknown step: {type(step).__name__}')


def build_script(phases: Phases, *, create_source_dir: bool = True) -> Text:
  '''Render phases to a shell script and collect its references.'''
  lines = ['set -eu']
  if create_source_dir:
    lines.extend(['mkdir -p "$NIX_BUILD_TOP/source"', 'cd "$NIX_BUILD_TOP/source"'])
  context: set[StorePath] = set()
  for phase in phases.items:
    if not phase.steps:
      continue
    lines.append(f'# phase: {phase.name}')
    for step in phase.steps:
      lines.append(_step_script(step))
      context.update(step.references())
  return Text('\n'.join(lines), frozenset(context))


class PackagePlan:
  '''Resolve packages to derivations through a store and a derivation graph.'''

  def __init__(
    self,
    store: Store,
    *,
    system: str = 'x86_64-linux',
    graph: DerivationGraph | None = None,
    cc: str | None = None,
    fetch_origins: bool = True,
  ) -> None:
    self.store = store
    self.system = system
    self.graph = graph if graph is not None else DerivationGraph(store.store_dir)
    self.cc = cc
    self.fetch_origins = fetch_origins
    self._derivations: dict[Package, Derivation] = {}
    self._visiting: set[str] = set()

  def _origin_path(self, origin: Origin) -> StorePath:
    '''Return an origin's store path, fetching it unless disabled.'''
    if self.fetch_origins:
      return ensure_origin(self.store, origin)
    return origin.store_path(self.store.store_dir)

  def materialize_origins(self, package: Package) -> None:
    '''Fetch every origin needed to build ``package`` and its inputs.'''
    seen: set[str] = set()

    def visit(current: Package) -> None:
      if current.store_name in seen:
        return
      seen.add(current.store_name)
      if current.fixed_origin is not None:
        ensure_origin(self.store, current.fixed_origin)
        return
      for dependency in (*current.inputs, *current.native_inputs):
        visit(dependency)
      if current.builder is not None:
        visit(current.builder)
      if current.source is not None:
        ensure_origin(self.store, current.source)
      for extra in current.sources:
        ensure_origin(self.store, extra)

    visit(package)

  def _fixed_derivation(self, package: Package) -> Derivation:
    origin = package.fixed_origin
    if origin is None:
      raise PackageError(f'{package.store_name}: missing fixed origin')
    path = self._origin_path(origin)
    output = Output(
      'out',
      kind=OutputKind.FIXED,
      hash=origin.sha256,
      recursive=origin.recursive,
    )
    derivation = Derivation(
      name=origin.name,
      system=self.system,
      builder=Text('/bin/sh'),
      args=(Text('-c'), Text('true')),
      outputs=(output,),
      input_srcs=frozenset(),
      substitutable=True,
    )
    fixed_path = self.graph.output_paths(derivation)['out']
    if fixed_path != path:
      raise PackageError(
        f'{package.store_name}: fixed output path {fixed_path} is not {path}'
      )
    self.graph.add(derivation)
    self._derivations[package] = derivation
    return derivation

  def derivation(self, package: Package) -> Derivation:
    '''Return the derivation for ``package``, building inputs recursively.'''
    cached = self._derivations.get(package)
    if cached is not None:
      return cached
    if package.fixed_origin is not None:
      return self._fixed_derivation(package)
    if package.store_name in self._visiting:
      raise PackageError(f'package cycle at {package.store_name}')
    self._visiting.add(package.store_name)
    try:
      dependencies: list[Package] = []
      seen: set[Package] = set()
      for dependency in (*package.inputs, *package.native_inputs):
        if dependency not in seen:
          seen.add(dependency)
          dependencies.append(dependency)
      if package.builder is not None and package.builder not in seen:
        seen.add(package.builder)
        dependencies.append(package.builder)

      input_drvs: dict[StorePath, frozenset[str]] = {}
      input_paths: dict[Package, Map[str, StorePath]] = {}
      for dependency in dependencies:
        input_derivation = self.derivation(dependency)
        input_drvs[self.graph.add(input_derivation)] = frozenset(
          input_derivation.output_names
        )
        input_paths[dependency] = self.graph.output_paths(input_derivation)

      if package.builder is not None:
        builder_path = input_paths[package.builder]['out']
        if package.builder.fixed_origin is not None:
          builder = Text(builder_path.path, frozenset({builder_path}))
        else:
          builder = Text(f'{builder_path.path}/bin/bash', frozenset({builder_path}))
      elif package.impure_host_toolchain:
        builder = Text('/bin/sh')
      else:
        raise PackageError(
          f'{package.store_name}: pure packages need builder= a package '
          'that provides bin/bash'
        )

      path_entries: list[str] = []
      path_context: set[StorePath] = set()
      for dependency, paths in input_paths.items():
        if dependency.fixed_origin is not None:
          continue
        for output in paths.values():
          path_entries.append(f'{output.path}/bin')
          path_context.add(output)
      if package.impure_host_toolchain:
        path_entries.extend(('/usr/local/bin', '/usr/bin', '/bin'))

      source = self._origin_path(package.source) if package.source is not None else None
      extra_sources: dict[str, StorePath] = {}
      for extra in package.sources:
        if extra.name in extra_sources:
          raise PackageError(
            f'{package.store_name}: duplicate extra source {extra.name!r}'
          )
        extra_sources[extra.name] = self._origin_path(extra)
      input_names: dict[str, StorePath] = {}
      for dependency, paths in input_paths.items():
        for output_name, output in paths.items():
          suffix = '' if output_name == 'out' else f'-{output_name}'
          input_names[f'{dependency.name}{suffix}'] = output
          input_names[f'{dependency.store_name}{suffix}'] = output
      phases = package.effective_phases
      script = _expand_inputs(
        build_script(phases, create_source_dir=package.needs_source_dir),
        input_names,
      )
      configure_flags = package.build_system.configure_flags + package.configure_flags
      make_flags = package.build_system.make_flags + package.make_flags

      environment: dict[str, Text] = dict(package.env.items())
      if self.cc is not None:
        environment.setdefault('CC', Text(self.cc))
      if package.builder is not None:
        environment.setdefault('SODS_SHELL', builder)
      if path_entries and 'PATH' not in environment:
        environment['PATH'] = Text(':'.join(path_entries), frozenset(path_context))
      if input_paths:
        input_lines: list[str] = []
        for dependency, paths in input_paths.items():
          for output_name, output in paths.items():
            suffix = '' if output_name == 'out' else f'-{output_name}'
            path = output.path
            input_lines.append(f'{dependency.name}{suffix}={path}')
            input_lines.append(f'{dependency.store_name}{suffix}={path}')
        environment.setdefault(
          'SODS_INPUTS',
          Text('\n'.join(input_lines), frozenset(path_context)),
        )
      if source is not None:
        environment['src'] = Text(str(source), frozenset({source}))
      if extra_sources:
        environment['SODS_SOURCES'] = Text(
          '\n'.join(f'{name}={path.path}' for name, path in extra_sources.items()),
          frozenset(extra_sources.values()),
        )
      environment['SODS_SOURCE_KIND'] = Text(
        'directory'
        if package.source is not None and package.source.directory
        else 'tarball'
      )
      if package.source_root:
        environment['SODS_SOURCE_ROOT'] = Text(package.source_root)
      environment['SODS_CONFIGURE_FLAGS'] = _flags_text(configure_flags, input_names)
      environment['SODS_MAKE_FLAGS'] = _flags_text(make_flags, input_names)
      environment['SODS_INSTALL_FLAGS'] = _flags_text(
        package.install_flags, input_names
      )
      environment['SODS_PACKAGE'] = Text(package.store_name)
      environment['SODS_VERSION'] = Text(package.version)

      derivation = Derivation(
        name=package.store_name,
        system=self.system,
        builder=builder,
        args=(Text('-c'), script),
        env=Map(environment.items()),
        outputs=tuple(Output(name) for name in package.outputs),
        input_drvs=Map(input_drvs.items()),
        input_srcs=frozenset(
          ({source} if source is not None else set()) | set(extra_sources.values())
        ),
        impure_host_toolchain=package.impure_host_toolchain,
        substitutable=not package.impure_host_toolchain,
      )
      self.graph.add(derivation)
      self._derivations[package] = derivation
      return derivation
    finally:
      self._visiting.discard(package.store_name)

  def build(
    self, package: Package, engine: BuildEngine, *, check: bool = False
  ) -> BuildResult:
    '''Plan and build a package through ``engine``.'''
    return engine.build(self.derivation(package), check=check)
