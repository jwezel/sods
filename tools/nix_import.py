#!/usr/bin/env python3
'''Import Nixpkgs packages into SODS and queue failures for triage.'''

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
  sys.path.insert(0, str(TOOLS_DIR))

from nix_blacklist import (
  load_filters,
  match_filter,
  prune_queue,
  record_blacklisted,
)  # noqa: E402
from nix_registry import render_registry as _render_registry  # noqa: E402

from sods.core.errors import SodsError
from sods.core.hashing import Hash
from sods.importers.nix import (
  MAX_DEPENDENCY_PACKAGES,
  BuiltinDependency,
  NixConversionError,
  NixImportError,
  NixNotAPackageError,
  NixSourceUnavailableError,
  NixUnavailableError,
  NixUnknownAttributeError,
  build_system_symbol,
  evaluate_nix_package,
  nix_module_name,
  package_from_nix,
  render_package,
  unknown_attribute_failure,
)
from sods import pkgs as sods_pkgs
from sods.pkgs import PACKAGES
from sods.pkgs.buildsystems import BuildSystem
from sods.pkgs.package import Package

TARGET_RE = re.compile(r'^[A-Za-z0-9_+-]+(\.[A-Za-z0-9_+-]+)*$')
REV_RE = re.compile(r'^[0-9a-f]{40}$')

# These build systems run through the host toolchain bridge; their Nix
# dependency graphs contain compiler toolchains and test-only packages, which
# are not separate SODS inputs.
HOST_TOOLCHAIN_BUILD_SYSTEMS = frozenset({'pyproject', 'setuptools', 'cargo', 'jar'})

# Fixed-output ``fetchurl`` packages are fetched by the host; their Nix graph
# only contains download tooling such as curl, which is not a SODS build input.
FETCH_ONLY_BUILD_SYSTEMS = frozenset({'fetchurl'})

# Build tools already provided by the impure host toolchain.  Converting their
# Nix derivations into SODS packages would pull in a full bootstrap toolchain
# (cmake -> libarchive -> glibc-locales, ...) instead of the package's actual
# dependencies.
HOST_TOOLCHAIN_TOOLS = frozenset(
  {
    'cmake',
    'cmake-minimal',
    'gnumake',
    'make',
    'meson',
    'ninja',
    'pkg-config',
    'pkgconf',
  }
)


class ProvidedPackageError(NixConversionError):
  '''A built-in SODS package already provides the Nixpkgs package name.'''


@dataclass
class ImportResult:
  attr: str
  package: str | None = None
  module: str | None = None
  queue_file: Path | None = None
  error: str | None = None
  blacklisted: bool = False

  @property
  def imported(self) -> bool:
    return self.error is None and not self.blacklisted


def _slug(text: str) -> str:
  slug = re.sub(r'[^A-Za-z0-9_]+', '_', text.replace('.', '__')).strip('_')
  return slug or 'package'


def _attr_package_name(attr: str) -> str:
  '''Return a package name derived from a Nix attribute path.'''
  return attr.rsplit('.', 1)[-1].lstrip('_') or attr


def _manifest_path(output_repo: Path) -> Path:
  return output_repo / 'imports' / 'nix' / 'imported.json'


def _queue_path(output_repo: Path, attr: str) -> Path:
  return output_repo / 'imports' / 'queue' / 'nix' / f'{_slug(attr)}.json'


def _queue_identity(attr: str, metadata: dict[str, Any] | None) -> str:
  '''Return the package identity that groups variant attr queue entries.

  Nixpkgs exposes one package through several attributes (versioned attrs,
  stdenv or wrapper variants, ``-with-plugins`` aliases).  All of them fail
  the same way and would each get their own triage session and copy of the
  dependency graph, so queue entries are collapsed by package name.
  '''
  if isinstance(metadata, dict):
    pname = metadata.get('pname')
    if isinstance(pname, str) and pname:
      return pname
    name = metadata.get('name')
    version = metadata.get('version')
    if isinstance(name, str) and name:
      if isinstance(version, str) and version and name.endswith(f'-{version}'):
        stripped = name[: -len(version) - 1]
        if stripped:
          return stripped
      return name
  return attr


def _load_queued_identities(output_repo: Path, revision: str) -> dict[str, str]:
  '''Map package identities to the attr whose queue entry triages them.'''
  identities: dict[str, str] = {}
  queue_dir = output_repo / 'imports' / 'queue' / 'nix'
  if not queue_dir.is_dir():
    return identities
  for path in sorted(queue_dir.glob('*.json')):
    try:
      data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      continue
    if not isinstance(data, dict):
      continue
    attr = data.get('attr')
    if not isinstance(attr, str) or not attr:
      continue
    if data.get('nixpkgs_rev') != revision:
      continue
    if data.get('status', 'needs-triage') not in ('needs-triage', 'needs-human'):
      continue
    metadata = data.get('metadata')
    identity = _queue_identity(attr, metadata if isinstance(metadata, dict) else None)
    identities.setdefault(identity, attr)
  return identities


def _manifest_provided_name(
  manifest: dict[str, dict[str, Any]], metadata: dict[str, Any] | None, attr: str
) -> str | None:
  '''Return the manifest package that already provides a failed attr's package.

  A Nixpkgs attribute that cannot be converted may still name a package that
  is already imported: sibling attributes of an imported package (for example
  ``electron_43`` for the ``electron-bin`` import) and versioned attrs whose
  canonical attribute was imported (for example ``corepack_24`` for
  ``corepack_22``).  Queueing them for triage only spends a session
  rediscovering the same package, so the importer records them as aliases.
  The eval payload's ``attr`` must name the same package identity so a plain
  pname collision cannot alias a different package.
  '''
  if not isinstance(metadata, dict):
    return None
  identity = _queue_identity(attr, metadata)
  if metadata.get('attr') != identity:
    return None
  entry = manifest.get(identity)
  if entry is None or entry.get('attr') == attr:
    return None
  return identity


def _module_path(output_repo: Path, module: str) -> Path:
  return output_repo / 'src' / 'sods_packages' / 'imported' / f'{module}.py'


def _module_owners(manifest: dict[str, dict[str, Any]]) -> dict[str, str]:
  '''Map generated module names to the manifest package that owns them.'''
  owners: dict[str, str] = {}
  for name, entry in manifest.items():
    module = entry.get('module')
    if isinstance(module, str) and module:
      owners.setdefault(module, name)
  return owners


def _collision_free_module_name(name: str, owners: dict[str, str]) -> str:
  '''Return a module name that no other package in the manifest owns.

  ``nix_module_name`` replaces every non-word character with ``_`` and strips
  the result, so distinct packages can share one module name (``avro-c`` and
  ``avro-c++`` both yield ``nix_avro_c``).  Writing the second package would
  overwrite the first module and leave its manifest entry naming a package
  that no longer exists, which makes the generated package set reject every
  entry (``entry 'X' is not a matching Package``).  Disambiguate the module
  with a digest of the package name; the mapping stays deterministic, so a
  later re-import of the same package resolves to the same module.
  '''
  module = nix_module_name(name)
  owner = owners.get(module)
  if owner is None or owner == name:
    return module
  digest = hashlib.sha256(name.encode('utf-8')).hexdigest()[:8]
  return f'{module}_{digest}'


def _graph_module_name(
  manifest: dict[str, dict[str, Any]],
  owners: dict[str, str],
  name: str,
) -> str | None:
  '''Return the generated module for a graph node, if it belongs to ``name``.

  A node whose package is already in the manifest keeps that entry's module
  (which may carry a collision digest).  When the plain slug is owned by a
  different package, return None so a refresh never rewrites another
  package's module.
  '''
  entry = manifest.get(name)
  if isinstance(entry, dict):
    module = entry.get('module')
    return module if isinstance(module, str) and module else None
  module = nix_module_name(name)
  owner = owners.get(module)
  if owner is not None and owner != name:
    return None
  return module


GENERATED_MODULE_HEADER = '# Generated by tools/nix_import.py; do not edit.'


def _module_matches_package(output_repo: Path, module: str, value: Package) -> bool:
  '''Return whether a generated module carries the graph node's identity.

  Dependencies are matched to modules by name, but Nixpkgs graphs carry
  several variants of one package (bootstrap or older versions).  Rewriting
  a module because a different variant needs another build system or check
  skip corrupts the canonical package that owns the module.
  '''
  identity = _module_identity(output_repo, module)
  return identity is None or identity == _package_identity(value)


def _refresh_build_systems(
  output_repo: Path,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
  '''Switch stale generated modules to the build system Nix selects.

  Generated dependency modules are reused by name, so a recipe whose build
  system mapping changed after its module was generated (for example OpenSSL,
  which now uses ``openssl-build-system`` instead of the autotools
  ``gnu-build-system`` that never ran its ``Configure`` script) keeps failing
  from every closure.  Walk the evaluated graph and rewrite plain generated
  modules whose ``build_system=`` symbol differs from the metadata; modules
  that are hand-edited or carry a ``phases`` override stay untouched.
  '''
  graph = metadata.get('dependencyGraph')
  if not isinstance(graph, dict):
    return []
  refreshed: list[str] = []
  seen: set[str] = set()
  known = manifest or {}
  owners = _module_owners(known)
  for node in graph.values():
    if not isinstance(node, dict):
      continue
    try:
      value = package_from_nix(node)
    except SodsError:
      continue
    if value.phases is not None:
      continue
    symbol = build_system_symbol(value.build_system)
    if symbol is None:
      continue
    module = _graph_module_name(known, owners, value.name)
    if module is None:
      continue
    if module in seen:
      continue
    seen.add(module)
    path = _module_path(output_repo, module)
    try:
      text = path.read_text(encoding='utf-8')
    except OSError:
      continue
    if not text.startswith(GENERATED_MODULE_HEADER):
      continue
    if 'phases=' in text:
      continue
    match = re.search(r'^  build_system=(\w+),$', text, re.MULTILINE)
    if match is None:
      continue
    current_symbol = match.group(1)
    if current_symbol == symbol:
      continue
    current = getattr(sods_pkgs, current_symbol, None)
    if not isinstance(current, BuildSystem):
      continue
    import_line = f'from sods.pkgs.buildsystems import {current_symbol}'
    if import_line not in text:
      continue
    if not _module_matches_package(output_repo, module, value):
      continue
    updated = text.replace(
      import_line, f'from sods.pkgs.buildsystems import {symbol}', 1
    )
    updated = updated.replace(
      f'  build_system={current_symbol},', f'  build_system={symbol},', 1
    )
    _write_if_changed(path, updated)
    refreshed.append(module)
  return refreshed


def _refresh_build_system_flags(
  output_repo: Path,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
  '''Backfill static upstream build flags into stale generated modules.

  The importer carries Nix ``configureFlags`` (``cmakeFlags``/``mesonFlags``
  for those build systems), ``makeFlags`` and ``installFlags`` into generated
  recipes, but modules rendered before that rule existed never receive them:
  dependency modules are reused by name, so a retry only re-renders the root
  package and its closure keeps building with upstream's default feature set
  (curl without ``--with-openssl`` fails on the missing TLS backend, gtk-doc
  without ``-Dtests=false`` builds its test suite, glibc without
  ``sysconfdir=@OUT@/etc`` tries to install ``/etc/rpc`` into the read-only
  sandbox).  Walk the evaluated graph and add each flag list the current
  importer would render that the module is missing; a flag list that is
  already set to something other than the importer's rendering marks the
  recipe as edited by hand and leaves the module untouched.
  '''
  graph = metadata.get('dependencyGraph')
  if not isinstance(graph, dict):
    return []
  refreshed: list[str] = []
  seen: set[str] = set()
  known = manifest or {}
  owners = _module_owners(known)
  for node in graph.values():
    if not isinstance(node, dict):
      continue
    try:
      value = package_from_nix(node)
    except SodsError:
      continue
    blocks = [
      (attribute, _render_flag_block(attribute, flags))
      for attribute, flags in (
        ('configure_flags', value.configure_flags),
        ('make_flags', value.make_flags),
        ('install_flags', value.install_flags),
      )
      if flags
    ]
    if not blocks:
      continue
    module = _graph_module_name(known, owners, value.name)
    if module is None or module in seen:
      continue
    seen.add(module)
    path = _module_path(output_repo, module)
    try:
      text = path.read_text(encoding='utf-8')
    except OSError:
      continue
    if not text.startswith(GENERATED_MODULE_HEADER):
      continue
    missing = [block for attribute, block in blocks if f'  {attribute}=(' not in text]
    if not missing:
      continue
    if any(
      f'  {attribute}=(' in text and block not in text for attribute, block in blocks
    ):
      continue
    match = re.search(r'^  build_system=(\w+),$', text, re.MULTILINE)
    if match is None:
      continue
    if not _module_matches_package(output_repo, module, value):
      continue
    if 'from sods.core.text import Text' not in text:
      position = text.find('from sods.')
      if position == -1:
        continue
      text = text[:position] + 'from sods.core.text import Text\n' + text[position:]
      match = re.search(r'^  build_system=(\w+),$', text, re.MULTILINE)
      if match is None:
        continue
    block = '\n' + '\n'.join(missing)
    updated = text[: match.end()] + block + text[match.end() :]
    _write_if_changed(path, updated)
    refreshed.append(module)
  return refreshed


def _render_flag_block(attribute: str, flags: tuple[Any, ...]) -> str:
  '''Render one generated flag tuple exactly as ``render_package`` does.'''
  return (
    f'  {attribute}=(\n'
    + ''.join(f'    Text({flag.value!r}),\n' for flag in flags)
    + '  ),'
  )


def _refresh_check_phase_skips(
  output_repo: Path,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
  '''Skip the check phase of stale generated modules whose Nix package does.

  The importer skips ``make check`` when the Nix package sets
  ``doCheck = false``, but modules generated before that rule existed still
  run their test suite.  Dependency modules are reused by name, so the skip is
  never rendered again and long closures burn their triage budget in slow
  check suites (libtool's ``make check`` alone takes minutes).  Walk the
  evaluated graph and add the skip to plain generated modules; a module that
  already sets ``phases`` or was edited by hand stays untouched.
  '''
  graph = metadata.get('dependencyGraph')
  if not isinstance(graph, dict):
    return []
  refreshed: list[str] = []
  seen: set[str] = set()
  known = manifest or {}
  owners = _module_owners(known)
  for node in graph.values():
    if not isinstance(node, dict) or node.get('doCheck') is not False:
      continue
    try:
      value = package_from_nix(node)
    except SodsError:
      continue
    if value.phases is None:
      continue
    module = _graph_module_name(known, owners, value.name)
    if module is None:
      continue
    if module in seen:
      continue
    seen.add(module)
    path = _module_path(output_repo, module)
    try:
      text = path.read_text(encoding='utf-8')
    except OSError:
      continue
    if not text.startswith(GENERATED_MODULE_HEADER):
      continue
    if 'phases=' in text:
      continue
    match = re.search(r'^  build_system=(\w+),$', text, re.MULTILINE)
    if match is None:
      continue
    symbol = match.group(1)
    build_system = getattr(sods_pkgs, symbol, None)
    if not isinstance(build_system, BuildSystem):
      continue
    if 'check' not in build_system.phases.names():
      continue
    if value.phases != build_system.phases.skip('check'):
      continue
    if not _module_matches_package(output_repo, module, value):
      continue
    updated = (
      text[: match.end()]
      + f"\n  phases={symbol}.phases.skip('check'),"
      + text[match.end() :]
    )
    _write_if_changed(path, updated)
    refreshed.append(module)
  return refreshed


def _refresh_licenses(
  output_repo: Path,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
  '''Backfill license metadata into stale generated modules.

  Generated dependency modules are reused by name, so modules rendered before
  the importer read Nixpkgs license expressions (and carried
  ``license_free``) keep an empty ``license``.  The public store then excludes
  every package whose graph includes one of them, so permissive packages never
  publish (MIT-licensed Rust crates were blocked by ``llvm`` and
  ``rust-analyzer``, whose compound licenses evaluated to nothing).  Walk the
  evaluated graph and fill in the license the current importer renders; a
  module that already carries ``license_free`` or was edited by hand stays
  untouched.
  '''
  graph = metadata.get('dependencyGraph')
  if not isinstance(graph, dict):
    return []
  refreshed: list[str] = []
  seen: set[str] = set()
  known = manifest or {}
  owners = _module_owners(known)
  for node in graph.values():
    if not isinstance(node, dict):
      continue
    try:
      value = package_from_nix(node)
    except SodsError:
      continue
    module = _graph_module_name(known, owners, value.name)
    if module is None or module in seen:
      continue
    seen.add(module)
    path = _module_path(output_repo, module)
    try:
      text = path.read_text(encoding='utf-8')
    except OSError:
      continue
    if not text.startswith(GENERATED_MODULE_HEADER):
      continue
    if 'license_free=' in text:
      continue
    match = re.search(r'^  license=.*,$', text, re.MULTILINE)
    if match is None:
      continue
    if not _module_matches_package(output_repo, module, value):
      continue
    current_text = match.group(0)[len('  license=') : -1]
    current_license = ''
    try:
      parsed = ast.literal_eval(current_text)
    except (SyntaxError, ValueError):
      parsed = None
    if isinstance(parsed, str):
      current_license = parsed
    if current_license != '' and value.license == '':
      # Never replace a known license with the empty metadata default.
      continue
    updated = text
    if value.license != current_license:
      updated = (
        text[: match.start()] + f'  license={value.license!r},' + text[match.end() :]
      )
    if value.license_free is not None:
      line = f'  license_free={value.license_free!r},\n'
      synopsis = re.search(r'^  synopsis=', updated, re.MULTILINE)
      if synopsis is not None:
        updated = updated[: synopsis.start()] + line + updated[synopsis.start() :]
      else:
        updated = updated.replace(
          f'  license={value.license!r},',
          f'  license={value.license!r},\n  license_free={value.license_free!r},',
          1,
        )
    if updated == text:
      continue
    _write_if_changed(path, updated)
    refreshed.append(module)
  return refreshed


def _refresh_dependency_inputs(
  output_repo: Path,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
  '''Add missing propagated dependency inputs to generated modules.

  Nixpkgs propagates a dependency's ``propagatedBuildInputs`` through build
  environment files, so a package can use a module that its direct input only
  receives transitively.  ``eval-package.nix`` now records that closure in the
  dependency graph; existing generated modules still carry only the direct
  inputs they were rendered with, so add the missing graph dependencies before
  conversion.
  '''
  graph = metadata.get('dependencyGraph')
  if not isinstance(graph, dict):
    return []
  refreshed: list[str] = []
  known = manifest or {}
  node_modules: dict[str, str] = {}
  node_values: dict[str, Package] = {}
  for key, node in graph.items():
    if not isinstance(node, dict):
      continue
    try:
      value = package_from_nix(node)
    except SodsError:
      continue
    entry = known.get(value.name)
    if isinstance(entry, dict):
      module = entry.get('module')
      if isinstance(module, str) and module:
        node_modules[key] = module
        node_values[key] = value
  seen: set[str] = set()
  imports_cache: dict[str, frozenset[str]] = {}
  for key, node in graph.items():
    if not isinstance(node, dict):
      continue
    module = node_modules.get(key)
    value = node_values.get(key)
    if module is None or value is None or module in seen:
      continue
    seen.add(module)
    raw_dependencies = node.get('dependencies')
    if not isinstance(raw_dependencies, list):
      continue
    wanted: list[str] = []
    for dependency_key in raw_dependencies:
      dependency_module = node_modules.get(dependency_key)
      if (
        dependency_module is not None
        and dependency_module != module
        and dependency_module not in wanted
        and _existing_import_cycle(
          output_repo, module, [dependency_module], imports_cache
        )
        is None
      ):
        wanted.append(dependency_module)
    if not wanted:
      continue
    path = _module_path(output_repo, module)
    try:
      text = path.read_text(encoding='utf-8')
    except OSError:
      continue
    if not text.startswith(GENERATED_MODULE_HEADER):
      continue
    if not _module_matches_package(output_repo, module, value):
      continue
    imports = set(
      re.findall(
        r'^from sods_packages\.imported\.(\w+) import \w+$', text, re.MULTILINE
      )
    )
    imports.update(re.findall(r'^from sods\.pkgs import (\w+)$', text, re.MULTILINE))
    block = re.search(r'(?ms)^  inputs=\(\n(.*?)^  \),$', text)
    if block is None and re.search(r'^  inputs=', text, re.MULTILINE):
      # A hand-edited recipe with a compact ``inputs=(a, b),`` tuple cannot
      # take an appended ``inputs=`` block: two keyword arguments are a
      # SyntaxError that breaks the generated package registry for every
      # package.  Such modules are maintained by hand, so leave them alone.
      continue
    existing = (
      set(re.findall(r'^\s+(\w+),$', block.group(1), re.MULTILINE)) if block else set()
    )
    missing = [name for name in wanted if name not in existing]
    if not missing:
      continue
    missing_imports = [name for name in missing if name not in imports]
    if missing_imports:
      import_lines = ''.join(
        f'from sods_packages.imported.{name} import {name}\n'
        for name in missing_imports
      )
      import_matches = list(re.finditer(r'^from \S+ import \w+\n', text, re.MULTILINE))
      if import_matches:
        position = import_matches[-1].end()
      else:
        position = len(GENERATED_MODULE_HEADER) + 1
      text = text[:position] + import_lines + text[position:]
    entry_lines = ''.join(f'    {name},\n' for name in missing)
    block = re.search(r'(?ms)^  inputs=\(\n(.*?)^  \),$', text)
    if block is not None:
      position = block.end(1)
      text = text[:position] + entry_lines + text[position:]
    else:
      marker = '  impure_host_toolchain=True,\n'
      index = text.find(marker)
      if index == -1:
        marker = '  synopsis='
        index = text.find(marker)
      if index == -1:
        continue
      text = text[:index] + f'  inputs=(\n{entry_lines}  ),\n' + text[index:]
    _write_if_changed(path, text)
    refreshed.append(module)
    imports_cache.pop(module, None)
  return refreshed


def _registry_path(output_repo: Path) -> Path:
  return output_repo / 'src' / 'sods_packages' / '__init__.py'


def _write_if_changed(path: Path, content: str) -> None:
  if path.is_file() and path.read_text(encoding='utf-8') == content:
    return
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(content, encoding='utf-8')


def _read_targets(path: Path) -> list[str]:
  if not path.is_file():
    raise ValueError(f'targets file not found: {path}')
  targets: list[str] = []
  for number, raw_line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
    line = raw_line.split('#', 1)[0].strip()
    if not line:
      continue
    if not TARGET_RE.fullmatch(line):
      raise ValueError(f'{path}:{number}: invalid target: {line!r}')
    if line not in targets:
      targets.append(line)
  return targets


def _read_rev(repo_root: Path, revision: str | None, revision_file: str) -> str:
  raw = revision
  if raw is None:
    path = Path(revision_file)
    if not path.is_absolute():
      path = repo_root / path
    if not path.is_file():
      raise ValueError(f'nixpkgs revision file not found: {path}')
    raw = path.read_text(encoding='utf-8').strip()
  if not REV_RE.fullmatch(raw):
    raise ValueError(f'invalid nixpkgs revision: {raw!r}')
  return raw


def _load_manifest(path: Path) -> dict[str, dict[str, Any]]:
  if not path.is_file():
    return {}
  raw = json.loads(path.read_text(encoding='utf-8'))
  if not isinstance(raw, dict):
    raise ValueError(f'invalid manifest: {path}')
  manifest: dict[str, dict[str, Any]] = {}
  for name, entry in raw.items():
    if not isinstance(name, str) or not isinstance(entry, dict):
      raise ValueError(f'invalid manifest entry: {name!r}')
    fields: dict[str, Any] = {}
    for key in ('attr', 'module', 'variable', 'nixpkgs_rev'):
      value = entry.get(key)
      if not isinstance(value, str):
        raise ValueError(f'invalid manifest field {key!r} for {name!r}')
      fields[key] = value
    aliases = entry.get('aliases')
    if aliases is not None:
      if not isinstance(aliases, list) or not all(
        isinstance(item, str) for item in aliases
      ):
        raise ValueError(f'invalid manifest field aliases for {name!r}')
      fields['aliases'] = aliases
    manifest[name] = fields
  return manifest


def _add_alias(
  manifest: dict[str, dict[str, Any]], existing_name: str, attr: str
) -> None:
  entry = manifest[existing_name]
  aliases = list(entry.get('aliases', ()))
  if attr not in aliases:
    aliases.append(attr)
    aliases.sort()
    entry['aliases'] = aliases


def _load_metadata(
  attr: str,
  revision: str,
  repo_root: Path,
  metadata_dir: Path | None,
  nix_bin: str = 'nix',
) -> dict[str, Any]:
  if metadata_dir is None:
    return evaluate_nix_package(attr, revision, repo_root=repo_root, nix_bin=nix_bin)
  slug = _slug(attr)
  error_path = metadata_dir / f'{slug}.err'
  if error_path.is_file():
    message = error_path.read_text(encoding='utf-8').strip()
    missing = unknown_attribute_failure(attr, message)
    if missing is not None:
      raise NixUnknownAttributeError(missing)
    raise NixImportError(message or f'nix eval failed for {attr}')
  path = metadata_dir / f'{slug}.json'
  if not path.is_file():
    raise NixImportError(f'missing metadata fixture for {attr}')
  try:
    payload = json.loads(path.read_text(encoding='utf-8'))
  except ValueError as error:
    raise NixImportError(f'invalid metadata fixture for {attr}: {error}') from error
  if not isinstance(payload, dict):
    raise NixImportError(f'invalid metadata fixture for {attr}: expected an object')
  return payload


# Fields the triage harness owns on a ``needs-triage`` queue entry.  A retry of
# the importer for a queued attr (the triage harness re-runs it before starting
# a session) rewrites the entry with the current failure, and dropping this
# bookkeeping would reset the attempt count and hide the previous session's
# findings from the prompt.
_TRIAGE_BOOKKEEPING_FIELDS = ('attempts', 'last_triage_at', 'last_triage_error')


def _existing_triage_bookkeeping(path: Path, attr: str) -> dict[str, Any]:
  '''Return the triage bookkeeping of an existing entry for the same attr.'''
  try:
    existing = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return {}
  if not isinstance(existing, dict) or existing.get('attr') != attr:
    return {}
  if existing.get('status', 'needs-triage') != 'needs-triage':
    return {}
  return {
    field: existing[field] for field in _TRIAGE_BOOKKEEPING_FIELDS if field in existing
  }


def _write_queue(
  output_repo: Path,
  attr: str,
  revision: str,
  error: str,
  metadata: dict[str, Any] | None,
  *,
  status: str = 'needs-triage',
  canonical: str | None = None,
) -> Path:
  path = _queue_path(output_repo, attr)
  payload = {
    'attr': attr,
    'nixpkgs_rev': revision,
    'status': status,
    'error': error,
    'metadata': metadata,
  }
  if canonical is not None:
    payload['canonical'] = canonical
  if status == 'needs-triage':
    payload = {**_existing_triage_bookkeeping(path, attr), **payload}
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(
    json.dumps(payload, indent=2, sort_keys=True) + '\n', encoding='utf-8'
  )
  return path


@dataclass
class _PlannedModule:
  name: str
  attr: str
  module: str
  rendered: str


def _is_host_toolchain_tool(node: dict[str, Any]) -> bool:
  '''Return whether a graph node is a host toolchain build tool.'''
  attr = node.get('attr')
  if isinstance(attr, str) and attr in HOST_TOOLCHAIN_TOOLS:
    return True
  name = node.get('pname')
  return isinstance(name, str) and name in HOST_TOOLCHAIN_TOOLS


def _is_bridge_dependency(node: dict[str, Any]) -> bool:
  '''Return whether a dependency graph node has no fetchable source.

  Nixpkgs setup hooks and bootstrap helpers (for example ``nuke-refs``) are
  derivations whose source is a local path without URL or hash.  They cannot
  be converted into SODS packages and remain the responsibility of the host
  toolchain bridge.
  '''
  source = node.get('source')
  if not isinstance(source, dict):
    return True
  url = source.get('url')
  urls = source.get('urls')
  has_url = (isinstance(url, str) and bool(url)) or (
    isinstance(urls, list) and any(isinstance(item, str) and item for item in urls)
  )
  sha256 = source.get('sha256')
  has_hash = isinstance(sha256, str) and bool(sha256)
  return not (has_url and has_hash)


def _is_non_package_dependency(node: dict[str, Any]) -> bool:
  '''Return whether a dependency graph node is a Nix hook or stdenv helper.

  Nixpkgs setup hooks (``packageKind`` ``hook``) and stdenv environments only
  exist inside a Nix build.  They are not standalone packages and SODS does
  not install them, so a dependency node of that kind must be skipped: a real
  package whose closure lists one (for example a Haskell application with
  ``cabal-pkg-config-version-hook``) otherwise fails to import with
  ``not-a-package`` even though the root package is convertible.
  '''
  return node.get('packageKind') in ('hook', 'stdenv')


def _resolve_root_package(
  attr: str,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]],
  existing_names: frozenset[str],
  owners: dict[str, str],
) -> tuple[Package, str]:
  value = package_from_nix(metadata)
  candidate = _attr_package_name(attr)
  if value.name in existing_names and value.name not in manifest:
    # A built-in SODS core package (for example ``bc`` or ``bison``) already
    # provides this name, so there is nothing to import and nothing an agent
    # could fix: queueing it for triage would only waste sessions.
    raise ProvidedPackageError(
      f'{value.name}: already provided by the built-in SODS package set'
    )
  previous = manifest.get(value.name)
  if previous is not None and previous['attr'] != attr:
    if candidate == value.name:
      # Canonical attributes (for example ``abseil-cpp``) supersede an older
      # import of the same package from a versioned or variant attribute
      # (for example ``abseil-cpp_202103``).
      if attr != value.name:
        raise ValueError(
          f'package name already imported from {previous["attr"]}: {value.name}'
        )
      return value, _collision_free_module_name(value.name, owners)
    if candidate in existing_names and candidate not in manifest:
      raise ProvidedPackageError(
        f'{candidate}: already provided by the built-in SODS package set'
      )
    previous = manifest.get(candidate)
    if previous is not None and previous['attr'] != attr:
      raise ValueError(
        f'package name already imported from {previous["attr"]}: {candidate}'
      )
    value = package_from_nix(metadata, name=candidate)
  return value, _collision_free_module_name(value.name, owners)


def _builtin_dependency_variable(name: str) -> str | None:
  '''Return the ``sods.pkgs`` variable for a built-in package, if any.'''
  variable = re.sub(r'\W+', '_', name).strip('_')
  value = getattr(sods_pkgs, variable, None)
  if isinstance(value, Package) and value.name == name:
    return variable
  return None


def _dependency_error(attr: str, node: dict[str, Any], error: SodsError) -> SodsError:
  '''Attribute a dependency conversion failure to the queued root package.

  A dependency that cannot be converted queues the root package, but its own
  error names only the dependency (for example ``dbus-test-runner:
  unsupported source URL: lp:...``).  Without the root attribute and the
  blocking dependency name a queue entry cannot be traced back to the
  package that needs triage, so the message always carries both.
  '''
  message = str(error)
  if message.startswith(f'{attr}: '):
    return error
  label = node.get('pname') or node.get('name')
  if isinstance(label, str) and label and not message.startswith(f'{label}: '):
    prefix = f'{attr}: dependency {label}: '
  else:
    prefix = f'{attr}: dependency: '
  return type(error)(f'{prefix}{message}')


def _literal(node: ast.AST | None) -> Any:
  '''Return a string constant from a generated package module.'''
  if isinstance(node, ast.Constant) and isinstance(node.value, str):
    return node.value
  return None


def _package_identity(value: Package) -> tuple[str, str, str]:
  '''Return the version, source hash, and commit of a package.'''
  origin = value.fixed_origin or value.source
  if origin is None:
    return (value.version, '', '')
  return (value.version, origin.sha256.sri(), origin.commit or '')


def _module_identity(output_repo: Path, module: str) -> tuple[str, str, str] | None:
  '''Read a generated module's package identity without importing it.'''
  path = output_repo / 'src' / 'sods_packages' / 'imported' / f'{module}.py'
  try:
    tree = ast.parse(path.read_text(encoding='utf-8'))
  except (OSError, SyntaxError):
    return None
  for statement in tree.body:
    if not isinstance(statement, ast.Assign):
      continue
    call = statement.value
    if not (
      isinstance(call, ast.Call)
      and isinstance(call.func, ast.Name)
      and call.func.id == 'package'
    ):
      continue
    values = {keyword.arg: keyword.value for keyword in call.keywords if keyword.arg}
    version = _literal(values.get('version')) or ''
    origin = values.get('source') or values.get('fixed_origin')
    raw_hash = None
    commit = ''
    if isinstance(origin, ast.Call):
      for keyword in origin.keywords:
        if keyword.arg == 'sha256':
          raw_hash = _literal(keyword.value)
        elif keyword.arg == 'commit':
          commit = _literal(keyword.value) or ''
    try:
      sha256 = Hash.parse(raw_hash).sri() if raw_hash else ''
    except SodsError:
      sha256 = raw_hash or ''
    return (version, sha256, commit)
  return None


def _disambiguated_dependency(
  value: Package,
  identity: tuple[str, str, str],
  manifest: dict[str, dict[str, Any]],
  planned_identities: dict[str, tuple[str, str, str]],
  output_repo: Path,
) -> Package:
  '''Rename a dependency whose name is already used by another version.'''

  def conflicts(name: str) -> bool:
    existing = manifest.get(name)
    if existing is not None:
      existing_identity = _module_identity(output_repo, existing['module'])
      if existing_identity is not None and existing_identity != identity:
        return True
    planned = planned_identities.get(name)
    return planned is not None and planned != identity

  if not conflicts(value.name):
    return value
  version = re.sub(r'[^A-Za-z0-9+._-]+', '_', value.version)
  if not version or version == '0':
    version = re.sub(r'[^A-Za-z0-9+._-]+', '_', identity[1].split('-', 1)[-1][:8])
  candidate = f'{value.name}-{version}'
  if conflicts(candidate):
    digest = re.sub(r'[^A-Za-z0-9+._-]+', '_', identity[1].split('-', 1)[-1][:8])
    candidate = f'{candidate}-{digest}'
  return value.override(name=candidate)


GENERATED_MODULE_IMPORT_RE = re.compile(
  r'^from sods_packages\.imported\.(\w+) import \1\s*$', re.MULTILINE
)


def _generated_module_imports(
  output_repo: Path, module: str, cache: dict[str, frozenset[str]]
) -> frozenset[str]:
  '''Return the generated modules one generated module imports.'''
  imports = cache.get(module)
  if imports is not None:
    return imports
  try:
    text = _module_path(output_repo, module).read_text(encoding='utf-8')
  except OSError:
    imports = frozenset()
  else:
    imports = frozenset(GENERATED_MODULE_IMPORT_RE.findall(text))
  cache[module] = imports
  return imports


def _existing_import_cycle(
  output_repo: Path,
  module: str,
  dependency_modules: list[str | BuiltinDependency],
  cache: dict[str, frozenset[str]],
) -> str | None:
  '''Return a dependency whose existing module transitively imports ``module``.

  Nixpkgs graphs contain test dependency cycles (``kyua`` checks with
  ``lutok`` while ``lutok``'s test suite needs ``kyua``).  When one side of
  such a cycle is already a generated module, reusing it as an input of the
  package being converted produces mutually importing modules and makes the
  whole ``sods_packages`` registry unimportable.  Report the offending input
  so the import queues the root for triage instead of breaking the package
  set.
  '''
  for dependency in dependency_modules:
    if not isinstance(dependency, str) or dependency == module:
      continue
    pending = [dependency]
    seen: set[str] = set()
    while pending:
      current = pending.pop()
      if current in seen:
        continue
      seen.add(current)
      for imported in _generated_module_imports(output_repo, current, cache):
        if imported == module:
          return dependency
        pending.append(imported)
  return None


def _plan_graph_import(
  attr: str,
  metadata: dict[str, Any],
  manifest: dict[str, dict[str, Any]],
  existing_names: frozenset[str],
  output_repo: Path,
) -> tuple[list[_PlannedModule], str]:
  graph = metadata.get('dependencyGraph')
  root_key = metadata.get('drvPath')
  if not isinstance(graph, dict) or not isinstance(root_key, str):
    raise NixConversionError(f'{attr}: invalid dependency graph')
  if root_key not in graph:
    raise NixConversionError(f'{attr}: dependency graph is missing root {root_key}')
  planned: list[_PlannedModule] = []
  planned_by_key: dict[str, str | BuiltinDependency | None] = {}
  planned_names: dict[str, str | BuiltinDependency] = {}
  planned_identities: dict[str, tuple[str, str, str]] = {}
  owners = _module_owners(manifest)
  visiting: set[str] = set()
  imports_cache: dict[str, frozenset[str]] = {}

  def visit(key: str) -> str | BuiltinDependency | None:
    if key in planned_by_key:
      return planned_by_key[key]
    if key in visiting:
      raise NixConversionError(f'{attr}: dependency cycle at {key}')
    node = graph.get(key)
    if not isinstance(node, dict):
      raise NixConversionError(f'{attr}: missing dependency node {key}')
    if key != root_key and _is_bridge_dependency(node):
      planned_by_key[key] = None
      return None
    if key != root_key and _is_host_toolchain_tool(node):
      planned_by_key[key] = None
      return None
    if key != root_key and _is_non_package_dependency(node):
      planned_by_key[key] = None
      return None
    raw_dependencies = node.get('dependencies', [])
    if not isinstance(raw_dependencies, list) or not all(
      isinstance(item, str) for item in raw_dependencies
    ):
      raise NixConversionError(f'{attr}: invalid dependencies for {key}')
    value: Package | None = None
    module = ''
    identity: tuple[str, str, str] | None = None
    if key != root_key:
      # Resolve the dependency name before descending: Nixpkgs graphs list
      # the same package several times (bootstrap variants, different
      # versions), but SODS packages are identified by name.  Reuse the
      # already planned or imported module instead of duplicating it.
      try:
        value = package_from_nix(node)
      except SodsError as error:
        raise _dependency_error(attr, node, error) from error
      identity = _package_identity(value)
      value = _disambiguated_dependency(
        value, identity, manifest, planned_identities, output_repo
      )
      existing = manifest.get(value.name)
      if existing is not None:
        planned_by_key[key] = existing['module']
        return existing['module']
      if value.name in planned_names:
        planned_by_key[key] = planned_names[value.name]
        return planned_names[value.name]
      if value.name in existing_names:
        variable = _builtin_dependency_variable(value.name)
        if variable is None:
          raise NixConversionError(
            f'{attr}: dependency package name already exists: {value.name}'
          )
        dependency = BuiltinDependency(variable)
        planned_by_key[key] = dependency
        return dependency
      module = _collision_free_module_name(value.name, owners)
    visiting.add(key)
    try:
      dependency_modules: list[str | BuiltinDependency] = []
      for dependency_key in raw_dependencies:
        dependency_module = visit(dependency_key)
        if (
          dependency_module is not None and dependency_module not in dependency_modules
        ):
          dependency_modules.append(dependency_module)
      if key == root_key:
        value, module = _resolve_root_package(
          attr, metadata, manifest, existing_names, owners
        )
        identity = _package_identity(value)
        attr_label = attr
        if value.name in planned_names:
          # Nixpkgs uses an override of the root package to break a test
          # dependency cycle (for example atf -> kyua -> atf.overrideAttrs
          # without install checks). The deeper variant is already planned;
          # reuse its module for the root instead of emitting a self-dependency
          # under the same SODS package name.
          module = planned_names[value.name]
          planned_by_key[key] = module
          planned[:] = [
            (
              _PlannedModule(item.name, attr, item.module, item.rendered)
              if item.name == value.name
              else item
            )
            for item in planned
          ]
          return module
      else:
        assert value is not None
        # A descendant may have planned this package name while recursing
        # (for example a bootstrap variant of the same package). Reuse that
        # completed module so generated imports stay acyclic.
        if value.name in planned_names:
          module = planned_names[value.name]
          planned_by_key[key] = module
          return module
        attr_label = f'dependency:{key}'
      cycle_dependency = _existing_import_cycle(
        output_repo, module, dependency_modules, imports_cache
      )
      if cycle_dependency is not None:
        raise NixConversionError(
          f'{attr}: dependency cycle: {module} imports {cycle_dependency} '
          f'which imports {module}'
        )
      try:
        rendered = render_package(value, dependency_modules=tuple(dependency_modules))
      except SodsError as error:
        if key == root_key:
          raise
        raise _dependency_error(attr, node, error) from error
      planned.append(_PlannedModule(value.name, attr_label, module, rendered))
      if len(planned) > MAX_DEPENDENCY_PACKAGES:
        raise NixConversionError(
          f'{attr}: dependency graph has {len(graph)} packages '
          f'(limit {MAX_DEPENDENCY_PACKAGES})'
        )
      planned_names[value.name] = module
      owners[module] = value.name
      if identity is not None:
        planned_identities[value.name] = identity
      planned_by_key[key] = module
      return module
    finally:
      visiting.discard(key)

  root_module = visit(root_key)
  if not isinstance(root_module, str):
    raise NixConversionError(f'{attr}: root package is missing a fetchable source')
  return planned, root_module


def run_import(
  repo_root: Path,
  targets: list[str],
  revision: str,
  *,
  output_repo: Path | None = None,
  metadata_dir: Path | None = None,
  existing_names: frozenset[str] = frozenset(),
  nix_bin: str = 'nix',
) -> list[ImportResult]:
  output_root = output_repo if output_repo is not None else repo_root
  filters = load_filters(repo_root)
  prune_queue(output_root, filters)
  manifest_path = _manifest_path(output_root)
  manifest = _load_manifest(manifest_path)
  queued_identities = _load_queued_identities(output_root, revision)
  results: list[ImportResult] = []
  for attr in targets:
    metadata: dict[str, Any] | None = None
    try:
      metadata = _load_metadata(
        attr, revision, repo_root, metadata_dir, nix_bin=nix_bin
      )
      matched_filter = (
        match_filter(
          filters,
          {'attr': attr, 'nixpkgs_rev': revision, 'metadata': metadata},
        )
        if filters
        else None
      )
      if matched_filter is not None:
        queue_file = _queue_path(output_root, attr)
        if queue_file.is_file():
          queue_file.unlink()
        record_blacklisted(output_root, attr, revision, matched_filter)
        results.append(ImportResult(attr=attr, blacklisted=True))
        continue
      # Refresh stale dependency modules before conversion: queued attrs fail
      # the import but still hand their closure to triage, where fast check
      # phases and the right build system keep the session inside its build
      # budget.
      _refresh_build_systems(output_root, metadata, manifest)
      _refresh_build_system_flags(output_root, metadata, manifest)
      _refresh_check_phase_skips(output_root, metadata, manifest)
      _refresh_licenses(output_root, metadata, manifest)
      _refresh_dependency_inputs(output_root, metadata, manifest)
      alias_attr = metadata.get('aliasOf')
      if isinstance(alias_attr, str) and alias_attr and alias_attr != attr:
        existing_name = next(
          (
            name
            for name, entry in manifest.items()
            if entry['attr'] == alias_attr or alias_attr in entry.get('aliases', ())
          ),
          None,
        )
        if existing_name is not None:
          _add_alias(manifest, existing_name, attr)
          queue_file = _queue_path(output_root, attr)
          if queue_file.is_file():
            queue_file.unlink()
          results.append(
            ImportResult(
              attr=attr,
              package=existing_name,
              module=manifest[existing_name]['module'],
            )
          )
          continue
      alias_entry = next(
        (name for name, entry in manifest.items() if attr in entry.get('aliases', ())),
        None,
      )
      if alias_entry is not None:
        queue_file = _queue_path(output_root, attr)
        if queue_file.is_file():
          queue_file.unlink()
        results.append(
          ImportResult(
            attr=attr, package=alias_entry, module=manifest[alias_entry]['module']
          )
        )
        continue
      value = package_from_nix(metadata)
      previous = manifest.get(value.name)
      if (
        previous is not None
        and previous['attr'] != attr
        and attr != value.name
        and metadata.get('attr') == value.name
      ):
        # Nixpkgs exposes the same derivation under legacy alias attributes.
        # The metadata payload carries the canonical package name (pname), so
        # reuse that package instead of planning a duplicate dependency graph.
        _add_alias(manifest, value.name, attr)
        queue_file = _queue_path(output_root, attr)
        if queue_file.is_file():
          queue_file.unlink()
        results.append(
          ImportResult(attr=attr, package=value.name, module=previous['module'])
        )
        continue
      dependency_entry = (
        previous
        if previous is not None
        and str(previous.get('attr', '')).startswith('dependency:')
        else None
      )
      if (
        dependency_entry is not None
        and dependency_entry.get('nixpkgs_rev') == revision
        and attr == value.name
      ):
        # The package was imported as another package's dependency and already
        # carries the inputs of that graph render.  The canonical attribute
        # only gives it its final name: re-rendering it as a host-toolchain
        # root (pyproject/cargo/jar) would drop those inputs.
        manifest[value.name] = {**dependency_entry, 'attr': attr}
        queue_file = _queue_path(output_root, attr)
        if queue_file.is_file():
          queue_file.unlink()
        results.append(
          ImportResult(attr=attr, package=value.name, module=dependency_entry['module'])
        )
        continue
      if isinstance(metadata.get('dependencyGraph'), dict) and (
        dependency_entry is not None
        or (
          metadata.get('buildSystem') not in HOST_TOOLCHAIN_BUILD_SYSTEMS
          and metadata.get('buildSystem') not in FETCH_ONLY_BUILD_SYSTEMS
        )
      ):
        planned, root_module = _plan_graph_import(
          attr, metadata, manifest, existing_names, output_root
        )
        root = next(item for item in planned if item.attr == attr)
        for item in planned:
          _write_if_changed(_module_path(output_root, item.module), item.rendered)
          manifest[item.name] = {
            'attr': item.attr,
            'module': item.module,
            'variable': item.module,
            'nixpkgs_rev': revision,
          }
        queue_file = _queue_path(output_root, attr)
        if queue_file.is_file():
          queue_file.unlink()
        results.append(ImportResult(attr=attr, package=root.name, module=root_module))
        continue
      value, module = _resolve_root_package(
        attr, metadata, manifest, existing_names, _module_owners(manifest)
      )
      rendered = render_package(value)
      module_path = _module_path(output_root, module)
      _write_if_changed(module_path, rendered)
      manifest[value.name] = {
        'attr': attr,
        'module': module,
        'variable': module,
        'nixpkgs_rev': revision,
      }
      queue_file = _queue_path(output_root, attr)
      if queue_file.is_file():
        queue_file.unlink()
      results.append(ImportResult(attr=attr, package=value.name, module=module))
    except NixUnavailableError as error:
      # The package cannot build on the import host (for example a
      # Darwin-only Nixpkgs package).  Record the outcome so the attr is not
      # retried, but keep it out of the triage queue.
      message = str(error)
      queue_file = _write_queue(
        output_root,
        attr,
        revision,
        message,
        metadata,
        status='unsupported-platform',
      )
      results.append(ImportResult(attr=attr, queue_file=queue_file, error=message))
    except ProvidedPackageError as error:
      # The name is already provided by a built-in SODS package: record the
      # outcome so the attr counts as processed, but keep it out of triage.
      message = str(error)
      queue_file = _write_queue(
        output_root,
        attr,
        revision,
        message,
        metadata,
        status='already-provided',
      )
      results.append(ImportResult(attr=attr, queue_file=queue_file, error=message))
    except NixNotAPackageError as error:
      # Nix build hooks are not standalone packages and must not enter triage.
      message = str(error)
      queue_file = _write_queue(
        output_root,
        attr,
        revision,
        message,
        metadata,
        status='not-a-package',
      )
      results.append(ImportResult(attr=attr, queue_file=queue_file, error=message))
    except NixUnknownAttributeError as error:
      # The attribute does not exist in the pinned Nixpkgs (for example a
      # manual package naming an attribute path Nixpkgs never defined, or a
      # stale target list).  Re-evaluating will always fail the same way, so
      # record the terminal outcome instead of sending it to triage.
      message = str(error)
      queue_file = _write_queue(
        output_root,
        attr,
        revision,
        message,
        metadata,
        status='unknown-attribute',
      )
      results.append(ImportResult(attr=attr, queue_file=queue_file, error=message))
    except NixSourceUnavailableError as error:
      # Local paths, requireFile/no-URL sources, and unsupported VCS schemes
      # cannot be converted from Nix metadata; keep them out of triage.
      message = str(error)
      queue_file = _write_queue(
        output_root,
        attr,
        revision,
        message,
        metadata,
        status='source-unavailable',
      )
      results.append(ImportResult(attr=attr, queue_file=queue_file, error=message))
    except (OSError, ValueError, SodsError) as error:
      message = str(error)
      identity = _queue_identity(attr, metadata)
      provided = _manifest_provided_name(manifest, metadata, attr)
      if provided is not None:
        # The package is already imported under another attribute, so triage
        # would only rediscover it.  Record the attribute as an alias of the
        # imported package and drop any stale queue entry for it.
        _add_alias(manifest, provided, attr)
        queue_file = _queue_path(output_root, attr)
        if queue_file.is_file():
          queue_file.unlink()
        results.append(
          ImportResult(attr=attr, package=provided, module=manifest[provided]['module'])
        )
        continue
      canonical = queued_identities.get(identity)
      if canonical is not None and canonical != attr:
        # Another attribute of the same package already has a triage entry.
        # Record this attr as handled so the worker treats it as processed,
        # but keep it out of triage and do not duplicate the dependency graph.
        queued_message = f'{identity}: already queued for triage as {canonical}'
        queue_file = _write_queue(
          output_root,
          attr,
          revision,
          queued_message,
          None,
          status='already-queued',
          canonical=canonical,
        )
        results.append(
          ImportResult(attr=attr, queue_file=queue_file, error=queued_message)
        )
        continue
      queued_identities[identity] = attr
      queue_file = _write_queue(output_root, attr, revision, message, metadata)
      results.append(ImportResult(attr=attr, queue_file=queue_file, error=message))
  _write_if_changed(
    manifest_path,
    json.dumps(manifest, indent=2, sort_keys=True) + '\n',
  )
  registry_path = _registry_path(output_root)
  _write_if_changed(registry_path, _render_registry(manifest))
  return results


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--repo-root', default='.')
  parser.add_argument(
    '--output-repo',
    default=None,
    help='repository where generated modules/manifest/queue are written (default: --repo-root)',
  )
  parser.add_argument('--targets', default='imports/nix/targets.txt')
  parser.add_argument('--nixpkgs-rev', default=None)
  parser.add_argument('--nixpkgs-rev-file', default='imports/nix/nixpkgs.rev')
  parser.add_argument(
    '--metadata-dir',
    default=None,
    help='read <slug>.json or <slug>.err fixtures instead of running nix',
  )
  parser.add_argument(
    '--nix-bin',
    default='nix',
    help='nix executable or wrapper (for example tools/nix-docker)',
  )
  arguments = parser.parse_args(argv)
  repo_root = Path(arguments.repo_root).resolve()
  output_repo = (
    Path(arguments.output_repo).resolve()
    if arguments.output_repo is not None
    else repo_root
  )
  try:
    targets_path = Path(arguments.targets)
    if not targets_path.is_absolute():
      targets_path = repo_root / targets_path
    targets = _read_targets(targets_path)
    revision = _read_rev(repo_root, arguments.nixpkgs_rev, arguments.nixpkgs_rev_file)
  except ValueError as error:
    print(f'nix-import: {error}', file=sys.stderr)
    return 2
  metadata_dir = (
    Path(arguments.metadata_dir).resolve()
    if arguments.metadata_dir is not None
    else None
  )
  results = run_import(
    repo_root,
    targets,
    revision,
    output_repo=output_repo,
    metadata_dir=metadata_dir,
    existing_names=frozenset(PACKAGES.keys()),
    nix_bin=arguments.nix_bin,
  )
  imported = 0
  queued = 0
  blacklisted = 0
  for result in results:
    if result.blacklisted:
      blacklisted += 1
      print(f'blacklisted {result.attr}')
    elif result.imported:
      imported += 1
      print(
        f'imported {result.attr} -> ' f'src/sods_packages/imported/{result.module}.py'
      )
    else:
      queued += 1
      queue_display = result.queue_file
      if queue_display is not None:
        try:
          queue_display = queue_display.relative_to(output_repo)
        except ValueError:
          pass
      print(f'queued {result.attr} -> {queue_display}: {result.error}')
  summary = f'summary: {imported} imported, {queued} queued'
  if blacklisted:
    summary += f', {blacklisted} blacklisted'
  print(summary)
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
