'''The build runner: inputs, sandbox, outputs, registration, --check.'''

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from sods.core.hashing import sha256
from sods.core.storepath import StorePath
from sods.core.values import Map, record
from sods.drv.derivation import Derivation
from sods.drv.graph import DerivationGraph
from sods.drv.output import OutputKind
from sods.engine.errors import BuildError
from sods.engine.sandbox import BuildUser, Sandbox, SandboxSpec
from sods.store.layout import log_dir as default_log_dir
from sods.store.nar import dump_path, remove_path
from sods.store.refs import scan_references
from sods.store.store import Store


@record
class BuildResult:
  '''The outcome of building one derivation.'''

  drv_path: StorePath
  outputs: Map[str, StorePath]
  log_path: Path | None
  built: bool
  duration: float


def write_derivation_graph(
  store: Store,
  graph: DerivationGraph,
  derivation: Derivation,
) -> StorePath:
  '''Write every derivation reachable from ``derivation`` to ``store``.

  A daemon build reloads inputs from the store, so a client must register the
  whole graph before asking the daemon to build the top derivation.
  '''
  seen: set[StorePath] = set()
  visiting: set[StorePath] = set()

  def visit(value: Derivation) -> StorePath:
    drv_path = graph.add(value)
    if drv_path in seen:
      return drv_path
    if drv_path in visiting:
      raise BuildError(f'derivation cycle at {drv_path}')
    visiting.add(drv_path)
    try:
      for input_path in value.input_drvs:
        input_derivation = graph.get(input_path)
        if input_derivation is None:
          raise BuildError(f'input derivation is not in the graph: {input_path}')
        visit(input_derivation)
      written = graph.write_drv(store, value)
      if written != drv_path:
        raise BuildError(f'store wrote {written} for {drv_path}')
      seen.add(drv_path)
      return drv_path
    finally:
      visiting.discard(drv_path)

  return visit(derivation)


def _chown(path: Path, user: BuildUser) -> None:
  try:
    os.chown(path, user.uid, user.gid)
  except OSError as error:
    raise BuildError(
      f'cannot give {path} to build user {user.name}: {error}'
    ) from error


def _reclaim_tree(path: Path, uid: int, gid: int) -> None:
  '''Return an output tree to the daemon, without following symlinks.'''
  try:
    os.lchown(path, uid, gid)
  except OSError as error:
    raise BuildError(f'cannot reclaim {path}: {error}') from error
  if path.is_symlink() or not path.is_dir():
    return
  for child in path.iterdir():
    _reclaim_tree(child, uid, gid)


class BuildEngine:
  '''Build derivations through a store and a sandbox.'''

  def __init__(
    self,
    store: Store,
    graph: DerivationGraph,
    sandbox: Sandbox,
    *,
    log_dir: Path | None = None,
    build_root: Path | None = None,
    extra_ro_binds: tuple[tuple[Path, str], ...] = (),
  ) -> None:
    self.store = store
    self.graph = graph
    self.sandbox = sandbox
    self.log_dir = Path(log_dir) if log_dir is not None else default_log_dir()
    self.build_root = Path(build_root) if build_root is not None else None
    self.extra_ro_binds = extra_ro_binds
    self._building: set[StorePath] = set()

  def build(self, derivation: Derivation, *, check: bool = False) -> BuildResult:
    '''Build ``derivation`` and return its output paths.

    Inputs are built first.  An already-valid derivation is a no-op unless
    ``check=True``, in which case it is rebuilt in the sandbox and compared
    with the registered NAR hashes without changing the store.
    '''
    drv_path = self.graph.add(derivation)
    if derivation.impure_host_toolchain and derivation.substitutable:
      raise BuildError(
        f'{derivation.name}: impure host-toolchain builds must be non-substitutable'
      )
    if drv_path in self._building:
      raise BuildError(f'build cycle at {drv_path}')
    outputs = self.graph.output_paths(derivation)
    if not check and all(self.store.is_valid_path(path) for path in outputs.values()):
      # Outputs prove the derivation's inputs were available when it was
      # registered.  Do not walk and rewrite the whole input graph again,
      # except when a parent needs this derivation's .drv to reference it.
      if not self.store.is_valid_path(drv_path):
        self._build_inputs(derivation)
        self.graph.write_drv(self.store, derivation)
      return BuildResult(drv_path, outputs, None, False, 0.0)
    self._building.add(drv_path)
    try:
      self._build_inputs(derivation)
      self.graph.write_drv(self.store, derivation)
      if derivation.is_fixed_output:
        if not all(self.store.is_valid_path(path) for path in outputs.values()):
          raise BuildError(
            f'{derivation.name}: fixed output was not fetched: {outputs["out"]}'
          )
        return BuildResult(drv_path, outputs, None, False, 0.0)
      valid = [self.store.is_valid_path(path) for path in outputs.values()]
      if check:
        if not all(valid):
          raise BuildError(f'--check requires an existing build: {drv_path}')
      elif all(valid):
        return BuildResult(drv_path, outputs, None, False, 0.0)
      elif any(valid):
        raise BuildError(f'{derivation.name}: some outputs are valid and some are not')
      return self._run(derivation, drv_path, outputs, check=check)
    finally:
      self._building.discard(drv_path)

  def _build_inputs(self, derivation: Derivation) -> None:
    for input_path in derivation.input_drvs:
      input_derivation = self.graph.get(input_path)
      if input_derivation is None:
        raise BuildError(f'input derivation is not in the graph: {input_path}')
      self.build(input_derivation, check=False)
      for output_path in self.graph.output_paths(input_derivation).values():
        if not self.store.is_valid_path(output_path):
          raise BuildError(f'input output was not registered: {output_path}')
    for source in derivation.input_srcs:
      if not self.store.is_valid_path(source):
        raise BuildError(f'input source is not valid: {source}')

  def _clear_leftover_output(self, path: StorePath, final: Path) -> None:
    '''Remove an unregistered output path left behind by a killed build.

    The engine creates an empty placeholder directory at every output path
    before the sandbox runs and removes it again just before renaming the
    built output into its place.  A build that is killed hard (session
    timeout, cancelled agent, crashed daemon) between those two steps leaves
    the placeholder, or the renamed but not yet registered tree, in the
    store.  Both are invalid store paths: the build then fails with
    "output path already exists" and can never be retried.  Unregistered
    paths are garbage by the store's contract, so drop the leftover and let
    the caller recreate the placeholder.  A registered output here would mean
    the build ran despite a valid derivation, which stays an error.
    '''
    if self.store.is_valid_path(path):
      raise BuildError(f'output path already exists: {final}')
    remove_path(final)

  def _input_library_path(self, derivation: Derivation) -> str:
    '''Return the library directories of the derivation's input closure.

    A build tool supplied by an input (cmake, meson, pkg-config, ...) links
    against its own dependency libraries, which are not direct inputs of the
    package being built.  SODS outputs carry no RUNPATH, so the dynamic loader
    finds those libraries only when their directories are on LD_LIBRARY_PATH.
    Inputs are visited breadth first, so a direct input's library wins over a
    same-named library deeper in the closure.  A directory providing
    libc.so.6 stays off the path: host tools started through the host loader
    abort when they load a foreign C library.
    '''
    directories: list[str] = []
    seen: set[StorePath] = set()
    frontier = list(derivation.input_drvs)
    while frontier:
      next_frontier: list[StorePath] = []
      for input_path in frontier:
        if input_path in seen:
          continue
        seen.add(input_path)
        input_derivation = self.graph.get(input_path)
        if input_derivation is None:
          raise BuildError(f'input derivation is not in the graph: {input_path}')
        for output in self.graph.output_paths(input_derivation).values():
          for name in ('lib', 'lib64'):
            directory = Path(output.path, name)
            if not directory.is_dir() or (directory / 'libc.so.6').exists():
              continue
            text = str(directory)
            if text not in directories:
              directories.append(text)
        for child in input_derivation.input_drvs:
          if child not in seen:
            next_frontier.append(child)
      frontier = next_frontier
    return ':'.join(directories)

  def _run(
    self,
    derivation: Derivation,
    drv_path: StorePath,
    outputs: Map[str, StorePath],
    *,
    check: bool,
  ) -> BuildResult:
    build_dir = Path(
      tempfile.mkdtemp(
        prefix='sods-build-',
        dir=str(self.build_root) if self.build_root is not None else None,
      )
    )
    (build_dir / 'tmp').mkdir()
    staging_root = Path(self.store.store_dir) / f'.sods-output-{uuid4().hex}'
    staging_root.mkdir(parents=True)

    staged: dict[str, Path] = {}
    placeholders: list[Path] = []
    renamed: list[Path] = []
    log_path = self.log_dir / f'{drv_path.basename}.log'
    started = time.monotonic()
    try:
      for name, path in outputs.items():
        stage = staging_root / name
        stage.mkdir()
        staged[name] = stage
        final = Path(path.path)
        if check:
          if not final.exists() and not final.is_symlink():
            raise BuildError(f'output disappeared before check: {final}')
        else:
          if final.exists() or final.is_symlink():
            self._clear_leftover_output(path, final)
          final.mkdir()
          placeholders.append(final)

      user = getattr(self.sandbox, 'build_user', None)
      if isinstance(user, BuildUser):
        for shared in (
          build_dir,
          build_dir / 'tmp',
          staging_root,
          *staged.values(),
        ):
          _chown(shared, user)

      env = {key: value.value for key, value in derivation.env.items()}
      for name, path in outputs.items():
        env[name] = str(path)
      env['SODS_OUTPUTS'] = '\n'.join(str(path) for path in outputs.values())
      env.setdefault('SODS_JOBS', str(os.cpu_count() or 1))
      # 1980-01-01T00:00:00Z: the ZIP timestamp floor, so zip-producing builds
      # (setuptools wheels, Python packages) accept the clamped mtime instead of
      # failing with "ZIP does not support timestamps before 1980".
      env.setdefault('SOURCE_DATE_EPOCH', '315532800')
      env.setdefault('TZ', 'UTC')
      env.setdefault('LC_ALL', 'C')
      env.setdefault('LANG', 'C')
      env['HOME'] = '/mnt'
      env['TMPDIR'] = '/mnt/tmp'
      env['NIX_BUILD_TOP'] = '/mnt'
      env['NIX_STORE'] = self.store.store_dir
      env['SODS_STORE'] = self.store.store_dir
      env['PWD'] = '/mnt'
      library_path = self._input_library_path(derivation)
      if library_path:
        existing = env.get('LD_LIBRARY_PATH')
        env['LD_LIBRARY_PATH'] = (
          f'{existing}:{library_path}' if existing else library_path
        )
      if derivation.impure_host_toolchain:
        env.setdefault('PATH', '/usr/local/bin:/usr/bin:/bin')

      spec = SandboxSpec(
        build_dir=build_dir,
        store_dir=self.store.store_dir,
        host_toolchain=derivation.impure_host_toolchain,
        output_mounts=tuple((staged[name], path) for name, path in outputs.items()),
        env=Map(env.items()),
        builder=derivation.builder.value,
        args=tuple(argument.value for argument in derivation.args),
        timeout=derivation.timeout,
        work_dir='/mnt',
        extra_ro_binds=self.extra_ro_binds,
      )
      status = self.sandbox.run(spec, log_path)
      if status != 0:
        raise BuildError(
          f'build of {derivation.name} failed with status {status}; ' f'log: {log_path}'
        )

      if check:
        for name, path in outputs.items():
          info = self.store.query_path_info(path)
          if info is None:
            raise BuildError(f'output is not registered: {path}')
          nar = dump_path(staged[name])
          if sha256(nar) != info.nar_hash or len(nar) != info.nar_size:
            raise BuildError(f'check failed for {path}: output is not reproducible')
        return BuildResult(
          drv_path, outputs, log_path, True, time.monotonic() - started
        )

      for name, path in outputs.items():
        final = Path(path.path)
        final.rmdir()
        placeholders.remove(final)
        os.rename(staged[name], final)
        renamed.append(final)
      if isinstance(user, BuildUser):
        for final in renamed:
          _reclaim_tree(final, os.geteuid(), os.getegid())

      candidates = set(self.store.query_all_valid_paths()) | set(outputs.values())
      references: dict[StorePath, frozenset[StorePath]] = {}
      allow_self = all(
        output.kind is OutputKind.INPUT_ADDRESSED for output in derivation.outputs
      )
      declared: set[StorePath] = set(derivation.input_srcs)
      # The input closure libraries are exposed on LD_LIBRARY_PATH, so build
      # tools can record transitive input paths in their outputs (Python writes
      # LD_LIBRARY_PATH into RUNSHARED/_sysconfigdata).  Those paths belong to
      # the known input closure, so accept references to the whole closure
      # while still rejecting undeclared store paths.
      closure_seen: set[StorePath] = set()
      frontier = list(derivation.input_drvs)
      while frontier:
        input_path = frontier.pop()
        if input_path in closure_seen:
          continue
        closure_seen.add(input_path)
        input_derivation = self.graph.get(input_path)
        if input_derivation is None:
          raise BuildError(f'input derivation is not in the graph: {input_path}')
        input_paths = self.graph.output_paths(input_derivation)
        requested = derivation.input_drvs.get(input_path)
        if requested is not None:
          for name in requested:
            declared.add(input_paths[name])
        else:
          declared.update(input_paths.values())
        for child in input_derivation.input_drvs:
          if child not in closure_seen:
            frontier.append(child)
      own_paths = set(outputs.values())
      declared |= own_paths

      for name, path in outputs.items():
        found = scan_references(Path(path.path), candidates)
        if path in found and not allow_self:
          raise BuildError(f'{derivation.name}: output {path} references itself')
        undeclared = found - declared
        if undeclared:
          names = ', '.join(sorted(str(reference) for reference in undeclared))
          raise BuildError(
            f'{derivation.name}: output references undeclared store paths: {names}'
          )
        if derivation.allowed_references is not None:
          unexpected = (found - own_paths) - derivation.allowed_references
          if unexpected:
            names = ', '.join(sorted(str(reference) for reference in unexpected))
            raise BuildError(
              f'{derivation.name}: output references not allowed: {names}'
            )
        references[path] = found

      self.store.register_paths(
        [(path, references[path]) for path in outputs.values()],
        deriver=drv_path,
        allow_self_references=allow_self,
      )
      return BuildResult(drv_path, outputs, log_path, True, time.monotonic() - started)
    except BaseException:
      for path in renamed:
        remove_path(path)
      for placeholder in placeholders:
        if placeholder.exists():
          placeholder.rmdir()
      raise
    finally:
      if staging_root.exists():
        remove_path(staging_root)
      if build_dir.exists():
        remove_path(build_dir)
