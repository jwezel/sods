'''Import package definitions from Nixpkgs metadata.'''

from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from sods.core.errors import SodsError
from sods.core.hashing import Hash, HashAlgorithm
from sods.core.storepath import valid_name
from sods.core.text import Text
from sods.core.values import Map
from sods.pkgs.buildsystems import (
  BuildSystem,
  cargo_build_system,
  cmake_build_system,
  font_build_system,
  gnu_build_system,
  gnu_out_of_tree_build_system,
  jar_build_system,
  meson_build_system,
  openssl_build_system,
  perl_build_system,
  pyproject_build_system,
  setuptools_build_system,
)
from sods.pkgs.errors import PackageError
from sods.pkgs.origin import Origin, origin
from sods.pkgs.package import Package, package


class NixImportError(SodsError):
  '''A Nix evaluation request failed.'''


class NixConversionError(PackageError):
  '''Nix metadata cannot be converted into a SODS package.'''


class NixUnavailableError(NixConversionError):
  '''The Nix package is not available on the import host platform.'''


class NixNotAPackageError(NixConversionError):
  '''The Nix attribute is a build hook or similar non-package derivation.'''


class NixSourceUnavailableError(NixConversionError):
  '''The source is local, has no URL, or uses an unsupported fetch scheme.'''


class NixUnknownAttributeError(NixConversionError):
  '''The attribute is not defined in the pinned Nixpkgs.'''


def unknown_attribute_failure(attr: str, detail: str) -> str | None:
  '''Return the terminal queue error when ``detail`` says ``attr`` is absent.

  ``evaluate_nix_package`` throws ``nix package not found: <attr>`` from its
  generated expression when Nixpkgs has no such attribute path.  That is
  deterministic (the pinned Nixpkgs will never gain the attribute), so the
  attribute must be recorded as a terminal outcome instead of a triage target:
  no Hermes session can add a Nixpkgs attribute.  Returns ``None`` for any
  other evaluation failure, which may still be transient.
  '''
  if f'nix package not found: {attr}' in detail:
    return f'{attr}: attribute not found in pinned Nixpkgs'
  return None


_BUILD_SYSTEMS: dict[str, tuple[str, BuildSystem]] = {
  'gnu': ('gnu_build_system', gnu_build_system),
  'gnu-out-of-tree': (
    'gnu_out_of_tree_build_system',
    gnu_out_of_tree_build_system,
  ),
  'openssl': ('openssl_build_system', openssl_build_system),
  'perl': ('perl_build_system', perl_build_system),
  'cmake': ('cmake_build_system', cmake_build_system),
  'fonts': ('font_build_system', font_build_system),
  'jar': ('jar_build_system', jar_build_system),
  'cargo': ('cargo_build_system', cargo_build_system),
  'meson': ('meson_build_system', meson_build_system),
  'pyproject': ('pyproject_build_system', pyproject_build_system),
  'setuptools': ('setuptools_build_system', setuptools_build_system),
}


def build_system_symbol(build_system: BuildSystem) -> str | None:
  '''Return the generated-module symbol for a mapped build system.'''
  for symbol, candidate in _BUILD_SYSTEMS.values():
    if candidate.name == build_system.name:
      return symbol
  return None


# Mirrors for ``mirror://site/path`` URLs, matching Nixpkgs' fetchurl
# definitions.  The first HTTP(S) entry becomes the primary URL and the rest
# are recorded as fallbacks.
_MIRROR_PREFIXES: dict[str, tuple[str, ...]] = {
  'apache': ('https://dlcdn.apache.org/', 'https://archive.apache.org/dist/'),
  'cpan': ('https://cpan.metacpan.org/',),
  'debian': ('https://httpredir.debian.org/debian/', 'https://ftp.debian.org/debian/'),
  'fedora': ('https://archives.fedoraproject.org/pub/fedora/',),
  'gentoo': ('https://distfiles.gentoo.org/',),
  'gnome': ('https://download.gnome.org/',),
  'gnu': ('https://ftpmirror.gnu.org/', 'https://ftp.gnu.org/pub/gnu/'),
  'hackage': ('https://hackage.haskell.org/package/',),
  'kde': ('https://download.kde.org/',),
  'kernel': ('https://cdn.kernel.org/pub/',),
  'pypi': ('https://files.pythonhosted.org/packages/source/',),
  'qt': ('https://download.qt.io/',),
  'samba': ('https://download.samba.org/pub/',),
  'savannah': (
    'https://download.savannah.gnu.org/releases/',
    'https://download.savannah.nongnu.org/releases/',
  ),
  'sourceforge': (
    'https://downloads.sourceforge.net/',
    'https://prdownloads.sourceforge.net/',
  ),
  'ubuntu': ('https://archive.ubuntu.com/ubuntu/',),
  'xfce': ('https://archive.xfce.org/',),
  'xorg': ('https://xorg.freedesktop.org/releases/', 'https://ftp.x.org/archive/'),
}

_TARGET_RE = re.compile(r'^[A-Za-z0-9_+-]+(\.[A-Za-z0-9_+-]+)*$')
_PLACEHOLDER_PATH_RE = re.compile(r'/[0-9a-z]{32,}(?:/|$)')
_UNRESOLVED_VARIABLE_RE = re.compile(r'\$[({][A-Za-z_][A-Za-z0-9_]*[)}]')
_REV_RE = re.compile(r'^[0-9a-f]{40}$')
_RENAME_WARNING_RE = re.compile(
  r"'([^']+)' has been renamed to(?:/replaced by)? '([^']+)'"
)

_ARCHIVE_SUFFIXES = (
  '.7z',
  '.tar',
  '.tar.bz2',
  '.tar.gz',
  '.tar.lz',
  '.tar.xz',
  '.tar.zst',
  '.tbz2',
  '.tgz',
  '.txz',
  '.zip',
)

MAX_DEPENDENCY_PACKAGES = 128


def _is_archive_url(url: str) -> bool:
  '''Return whether ``url`` points at a source archive rather than a git repo.

  ``fetchFromGitHub`` and ``fetchzip`` expose a ``rev`` attribute on tarball
  sources, so a revision alone does not mean the source must be cloned.
  '''
  path = urlparse(url).path.lower()
  if '/archive/' in path or '/releases/download/' in path:
    return True
  return path.endswith(_ARCHIVE_SUFFIXES)


def _text(value: object) -> str:
  return value if isinstance(value, str) else ''


def _license_free(payload: dict[str, Any]) -> bool | None:
  value = payload.get('licenseFree')
  return value if isinstance(value, bool) else None


def nix_module_name(name: str) -> str:
  '''Return the module and variable name for a converted package.'''
  slug = re.sub(r'\W+', '_', name).strip('_')
  if not slug or slug[0].isdigit():
    slug = f'pkg_{slug}'
  return f'nix_{slug}'


def _store_safe_name(value: str) -> str:
  '''Return a store-path-safe package name derived from ``value``.'''
  if valid_name(value):
    return value
  cleaned = re.sub(r'[^A-Za-z0-9+._?=-]+', '-', value).strip('-')
  return cleaned if valid_name(cleaned) else ''


def _package_name(payload: dict[str, Any], attr: str) -> str:
  '''Return the package name from ``pname``, the derivation name, or the attr.'''
  pname = _text(payload.get('pname'))
  name = _text(payload.get('name'))
  version = _text(payload.get('version'))
  if pname and valid_name(pname):
    return pname
  stripped = ''
  if name and version and name.endswith(f'-{version}'):
    stripped = name[: -len(version) - 1]
  if stripped and valid_name(stripped):
    return stripped
  # Nixpkgs overlays occasionally expose a package whose ``pname`` carries
  # characters a store path cannot hold (for example the flake attribute path
  # ``nix-community/composer-local-repo-plugin``).  The derivation ``name`` is
  # what Nix actually built, so its store-safe spelling wins; fall back to the
  # sanitized attribute path only when no usable derivation name exists.
  for candidate in (stripped, pname, name, attr.rsplit('.', 1)[-1]):
    safe = _store_safe_name(candidate)
    if safe:
      return safe
  return ''


def _package_version(payload: dict[str, Any], name: str) -> str:
  version = _text(payload.get('version'))
  full_name = _text(payload.get('name'))
  prefix = f'{name}-'
  named = (
    full_name[len(prefix) :]
    if full_name.startswith(prefix) and full_name != prefix
    else ''
  )
  if version and valid_name(f'{name}-{version}'):
    return version
  # Nixpkgs recipes often build a store-safe ``name`` from a version that
  # carries characters a store path cannot hold (for example the comma in
  # ``dediprog-sf100-linux-1.14.21,x``).  The derivation name is what Nix
  # actually built, so prefer its suffix over an unusable raw version.
  if named and valid_name(f'{name}-{named}'):
    return named
  if version:
    return version
  # Helper derivations built inside another package's recipe (for example
  # ``caelestia-m3shapes``) often set a plain ``name`` without a version.
  # Match the SODS Package default instead of rejecting the dependency.
  return '0'


def _expand_mirror_url(name: str, url: str) -> tuple[str, ...]:
  '''Expand a ``mirror://site/path`` URL into its HTTP(S) mirror URLs.'''
  match = re.fullmatch(r'mirror://([a-z0-9]+)/(.+)', url)
  if match is None:
    raise NixConversionError(f'{name}: unsupported source URL: {url}')
  site, path = match.groups()
  prefixes = _MIRROR_PREFIXES.get(site)
  if prefixes is None:
    raise NixConversionError(f'{name}: unsupported mirror site: mirror://{site}/')
  return tuple(f'{prefix}{path}' for prefix in prefixes)


def _sourceforge_svn_snapshot_url(url: str, rev: str) -> str | None:
  '''Return the SourceForge code-snapshot archive for an SVN source URL.'''
  parsed = urlparse(url)
  if parsed.scheme != 'svn' or parsed.netloc != 'svn.code.sf.net' or not rev:
    return None
  parts = [part for part in parsed.path.split('/') if part]
  if len(parts) < 4 or parts[0] != 'p':
    return None
  project, repo = parts[1], parts[2]
  branch = '-'.join(parts[3:])
  snapshot = f'{project}-{repo}-r{rev}-{branch}.zip'
  return (
    f'https://sourceforge.net/code-snapshots/svn/{project[0]}/'
    f'{project[:2]}/{project}/{repo}/{snapshot}'
  )


def _fetch_url(url: str) -> str:
  '''Return an HTTP(S) URL for ``url``.

  Nixpkgs still records some git sources with the unauthenticated ``git://``
  transport; SODS fetches git origins over HTTPS, which serves the same
  repositories on the hosts Nixpkgs uses.
  '''
  if url.startswith('git://'):
    return f'https://{url[len("git://") :]}'
  return url


def _resolve_urls(name: str, url: str, urls: tuple[str, ...]) -> tuple[str, ...]:
  '''Return the primary URL followed by any fallbacks, expanding mirrors.'''
  primary_url = url
  resolved: list[str] = []
  if url.startswith('mirror://'):
    expanded = _expand_mirror_url(name, url)
    url = expanded[0]
    resolved.extend(expanded[1:])
  url = _fetch_url(url)
  if not url.startswith(('http://', 'https://', 'ftp://')):
    raise NixSourceUnavailableError(
      f'{name}: unsupported source URL: {url or "missing"}'
    )
  for item in urls:
    if item == primary_url:
      continue
    if item.startswith('mirror://'):
      resolved.extend(_expand_mirror_url(name, item))
    else:
      resolved.append(_fetch_url(item))
  mirrors = tuple(dict.fromkeys(item for item in resolved if item != url))
  return (url, *mirrors)


def _fetchurl_source(payload: dict[str, Any]) -> dict[str, Any] | None:
  '''Return fetchurl metadata for a payload without a separate ``src``.

  Nix fixed-output fetchurl derivations expose their URL and hash directly on
  the derivation.  ``imports/nix/eval-package.nix`` normally turns those into a
  ``source`` object, but accept the raw shape as well for older queue data.
  '''
  hash_text = _text(payload.get('outputHash')) or _text(payload.get('sha256'))
  if not hash_text:
    return None
  raw_urls = payload.get('urls')
  urls = (
    [item for item in raw_urls if isinstance(item, str) and item]
    if isinstance(raw_urls, list)
    else []
  )
  url = _text(payload.get('url')) or (urls[0] if urls else '')
  if not url and not urls:
    return None
  if url and not urls:
    urls = [url]
  raw_resolved = payload.get('resolvedUrls')
  resolved = (
    [item for item in raw_resolved if isinstance(item, str) and item]
    if isinstance(raw_resolved, list)
    else []
  )
  return {
    'name': _text(payload.get('name')),
    'url': url,
    'urls': urls,
    'resolvedUrls': resolved,
    'sha256': hash_text,
    'outputHashAlgo': _text(payload.get('outputHashAlgo')),
    'outputHashMode': _text(payload.get('outputHashMode')) or 'flat',
    'rev': '',
    'submodules': False,
  }


def _nix_source(payload: dict[str, Any], name: str, version: str) -> Origin:
  raw = payload.get('source')
  if not isinstance(raw, dict):
    raw = _fetchurl_source(payload)
  if not isinstance(raw, dict):
    reason = payload.get('sourceReason')
    if reason == 'local':
      raise NixSourceUnavailableError(
        f'{name}: source is a local path, not a fetchable URL'
      )
    if reason == 'patched':
      raise NixSourceUnavailableError(
        f'{name}: source is patched by applyPatches; patches cannot be imported'
      )
    raise NixConversionError(f'{name}: missing source metadata')
  source_name = _text(raw.get('name')) or f'{name}-{version}'
  raw_urls = raw.get('urls')
  urls: tuple[str, ...] = ()
  if isinstance(raw_urls, list):
    urls = tuple(item for item in raw_urls if isinstance(item, str) and item)
  raw_resolved = raw.get('resolvedUrls')
  resolved: tuple[str, ...] = ()
  if isinstance(raw_resolved, list):
    resolved = tuple(
      item
      for item in raw_resolved
      if isinstance(item, str) and item.startswith(('http://', 'https://', 'ftp://'))
    )
  url = resolved[0] if resolved else _text(raw.get('url')) or (urls[0] if urls else '')
  if not url:
    raise NixSourceUnavailableError(f'{name}: source has no fetchable URL')
  if resolved:
    expanded_urls = resolved
  else:
    expanded_urls = urls
  rev = _text(raw.get('rev'))
  snapshot = _sourceforge_svn_snapshot_url(url, rev)
  if snapshot is not None:
    url = snapshot
    expanded_urls = tuple(
      _sourceforge_svn_snapshot_url(item, rev) or item for item in expanded_urls
    )
  url, *fallbacks = _resolve_urls(name, url, expanded_urls)
  mirrors = tuple(fallbacks)
  hash_text = _text(raw.get('sha256'))
  if not hash_text:
    raise NixConversionError(f'{name}: missing source hash')
  algorithm = _text(raw.get('outputHashAlgo')) or None
  try:
    digest = Hash.parse(hash_text, algorithm=algorithm)
  except (SodsError, ValueError) as error:
    raise NixConversionError(f'{name}: invalid source hash: {hash_text!r}') from error
  mode = _text(raw.get('outputHashMode')) or 'flat'
  submodules = raw.get('submodules') is True
  is_git = bool(rev) and (submodules or not _is_archive_url(url))
  if is_git:
    if mode != 'recursive':
      raise NixConversionError(f'{name}: git source must use recursive hash mode')
    try:
      return origin(
        name=source_name,
        sha256=digest,
        url=url,
        urls=mirrors,
        method='git-fetch',
        recursive=True,
        directory=True,
        commit=rev,
        submodules=submodules,
      )
    except SodsError as error:
      raise NixConversionError(f'{name}: invalid source: {error}') from error
  if mode == 'recursive':
    try:
      return origin(
        name=source_name,
        sha256=digest,
        url=url,
        urls=mirrors,
        recursive=True,
        directory=True,
      )
    except SodsError as error:
      raise NixConversionError(f'{name}: invalid source: {error}') from error
  if mode != 'flat':
    raise NixConversionError(f'{name}: unsupported source hash mode: {mode}')
  try:
    return origin(name=source_name, sha256=digest, url=url, urls=mirrors)
  except SodsError as error:
    raise NixConversionError(f'{name}: invalid source: {error}') from error


def _strip_archive_suffix(name: str) -> str:
  '''Return ``name`` without a trailing archive extension.'''
  lower = name.lower()
  for suffix in sorted(_ARCHIVE_SUFFIXES, key=len, reverse=True):
    if lower.endswith(suffix):
      return name[: -len(suffix)]
  return name


def _source_root(
  payload: dict[str, Any], package_name: str, version: str, source: Origin
) -> str:
  '''Return the subdirectory Nix's ``sourceRoot`` selects inside the source.'''
  raw = _text(payload.get('sourceRoot')).strip()
  if not raw or raw in ('.', '/'):
    return ''
  parts = [part for part in raw.split('/') if part and part != '.']
  if not parts:
    return ''
  if raw.startswith('/') or any(part == '..' for part in parts):
    raise NixConversionError(f'{package_name}: invalid sourceRoot: {raw!r}')
  # A sourceRoot parsed from ``postUnpack`` is already the suffix after the
  # archive's unpack root (for example ``${sourceRoot}/source`` becomes
  # ``source``), so do not strip that directory again.
  if payload.get('sourceRootFromPostUnpack') is True:
    return '/'.join(parts)
  # Nix paths start with the unpacked archive directory, which SODS already
  # strips from directory origins and tarballs.
  unpack_roots = {
    'source',
    f'{package_name}-{version}',
    _text(payload.get('name')),
  }
  if source.name:
    unpack_roots.add(source.name)
    unpack_roots.add(_strip_archive_suffix(source.name))
  unpack_roots.discard('')
  if len(parts) == 1:
    return '' if parts[0] in unpack_roots else parts[0]
  if parts[0] in unpack_roots:
    return '/'.join(parts[1:])
  return '/'.join(parts)


def _cmake_source_root(
  payload: dict[str, Any], package_name: str, build_name: str, source_root: str
) -> str:
  '''Fold Nixpkgs' ``cmakeDir``/``cmakeBuildDir`` into the source root.

  The Nixpkgs cmake hook creates ``cmakeBuildDir`` (default ``build``)
  inside the source tree, enters it and runs ``cmake $cmakeDir``, where
  ``cmakeDir`` defaults to ``..``.  Recipes that point ``cmakeDir`` at a
  subdirectory keep ``CMakeLists.txt`` below the source root, so the build
  needs that directory as its source root instead of the repository root.
  '''
  if build_name != 'cmake':
    return source_root
  raw = _text(payload.get('cmakeDir')).strip()
  if not raw:
    return source_root
  build_dir = _text(payload.get('cmakeBuildDir')).strip() or 'build'
  if payload.get('dontUseCmakeBuildDir') is True:
    build_dir = '.'
  joined = posixpath.normpath(posixpath.join(source_root or '.', build_dir, raw))
  if joined == '.':
    return ''
  if joined.startswith('..') or joined.startswith('/'):
    raise NixConversionError(f'{package_name}: invalid cmakeDir: {raw!r}')
  return joined


def _static_flags(payload: dict[str, Any], attribute: str) -> tuple[Text, ...]:
  '''Return the static entries of a Nixpkgs flag list.

  Nixpkgs recipes set ``configureFlags`` (autotools), ``cmakeFlags`` and
  ``mesonFlags`` to enable required features and paths, and pass
  ``installFlags`` to ``make install`` (glibc uses it to move sysconf files
  into the output).  The evaluation keeps only flags without Nix store
  context (flags referencing dependencies cannot be mapped to SODS inputs).
  ``$(out)`` and ``${out}`` are rewritten to ``@OUT@``, which the build
  scripts expand to the package output at build time.  Nix
  ``builtins.placeholder`` values carry no string context either, so their
  bare-hash paths are dropped explicitly.

  Any other ``$(name)``/``${name}`` reference names a Nix build variable
  (``CC_FOR_BUILD``, ``dev``, ...) that the SODS build environment leaves
  undefined: make expands the flag to an empty value and the command line
  breaks (``HOSTCC:=$(CC_FOR_BUILD)`` cleared ``HOSTCC`` for linux-headers
  and turned the kernel's host compile into a missing command).  Such flags
  are dropped so the upstream default applies.
  '''
  raw = payload.get(attribute)
  if not isinstance(raw, list):
    return ()
  flags: list[Text] = []
  for item in raw:
    if not isinstance(item, str) or not item or '/nix/store/' in item:
      continue
    # Nix placeholders (``builtins.placeholder "dev"``) look like
    # ``/<32-char-hash>/...`` and carry no string context; they cannot be
    # mapped to a SODS output and must not leak into build flags.
    if _PLACEHOLDER_PATH_RE.search(item):
      continue
    rewritten = item.replace('$(out)', '@OUT@').replace('${out}', '@OUT@')
    if _UNRESOLVED_VARIABLE_RE.search(rewritten):
      continue
    flags.append(Text(rewritten))
  return tuple(flags)


def _build_system_flags(payload: dict[str, Any], build_name: str) -> tuple[Text, ...]:
  '''Return static upstream configure flags for the package's build system.'''
  attribute = {
    'cmake': 'cmakeFlags',
    'meson': 'mesonFlags',
  }.get(build_name, 'configureFlags')
  return _static_flags(payload, attribute)


def package_from_nix(
  payload: dict[str, Any],
  *,
  name: str | None = None,
  dependencies: tuple[Package, ...] = (),
) -> Package:
  '''Convert a Nixpkgs metadata payload into a SODS package value.'''
  if not isinstance(payload, dict):
    raise NixConversionError('metadata must be a JSON object')
  attr = _text(payload.get('attr'))
  package_name = name or _package_name(payload, attr)
  if not package_name:
    raise NixConversionError('missing package name')
  if payload.get('packageKind') == 'stdenv':
    raise NixNotAPackageError(
      f'{package_name}: Nix stdenv build environment (not a standalone package)'
    )
  version = _package_version(payload, package_name)
  if payload.get('availableOnHost') is False:
    supported = payload.get('platforms')
    platforms = (
      ', '.join(item for item in supported if isinstance(item, str))
      if isinstance(supported, list)
      else ''
    )
    suffix = f' (Nixpkgs platforms: {platforms})' if platforms else ''
    raise NixUnavailableError(
      f'{package_name}: not available on the import host platform{suffix}'
    )
  if payload.get('packageKind') == 'hook':
    raise NixNotAPackageError(
      f'{package_name}: Nix build hook (not a standalone package)'
    )
  raw_outputs = payload.get('outputs')
  outputs: tuple[str, ...] = ('out',)
  if isinstance(raw_outputs, list):
    parsed = tuple(str(item) for item in raw_outputs if isinstance(item, str) and item)
    if parsed:
      outputs = parsed
  build_name = _text(payload.get('buildSystem'))
  if build_name == 'fetchurl':
    if outputs != ('out',):
      raise NixConversionError(f'{package_name}: fetchurl packages only support out')
    source = _nix_source(payload, package_name, version)
    try:
      return package(
        name=package_name,
        version=version,
        fixed_origin=source,
        synopsis=_text(payload.get('description')),
        home_page=_text(payload.get('homepage')),
        license=_text(payload.get('license')),
        license_free=_license_free(payload),
      )
    except (SodsError, ValueError) as error:
      raise NixConversionError(f'{package_name}: {error}') from error
  if build_name not in _BUILD_SYSTEMS:
    raise NixConversionError(
      f'{package_name}: unsupported build system: {build_name or "missing"}'
    )
  _, build_system = _BUILD_SYSTEMS[build_name]
  phases = None
  if payload.get('doCheck') is False and 'check' in build_system.phases.names():
    phases = build_system.phases.skip('check')
  source = _nix_source(payload, package_name, version)
  source_root = _source_root(payload, package_name, version, source)
  source_root = _cmake_source_root(payload, package_name, build_name, source_root)
  configure_flags = _build_system_flags(payload, build_name)
  make_flags = _static_flags(payload, 'makeFlags')
  install_flags = _static_flags(payload, 'installFlags')
  env = Map()
  if build_name == 'fonts':
    font_flags = [
      flag
      for flag in ('dontInstallFonts', 'dontInstallWebfonts')
      if payload.get(flag) is True
    ]
    if font_flags:
      env = Map([(flag, Text('1')) for flag in font_flags])
  try:
    return package(
      name=package_name,
      version=version,
      source=source,
      build_system=build_system,
      phases=phases,
      configure_flags=configure_flags,
      make_flags=make_flags,
      install_flags=install_flags,
      outputs=outputs,
      source_root=source_root,
      inputs=dependencies,
      env=env,
      impure_host_toolchain=True,
      synopsis=_text(payload.get('description')),
      home_page=_text(payload.get('homepage')),
      license=_text(payload.get('license')),
      license_free=_license_free(payload),
    )
  except (SodsError, ValueError) as error:
    raise NixConversionError(f'{package_name}: {error}') from error


@dataclass(frozen=True)
class BuiltinDependency:
  '''A dependency provided by the built-in SODS package set.'''

  variable: str


def _render_origin(source: Origin, argument: str) -> list[str]:
  '''Render an origin constructor argument.'''
  rendered_hash = source.sha256.base32()
  if source.sha256.algorithm is not HashAlgorithm.SHA256:
    rendered_hash = source.sha256.sri()
  lines = [
    f'  {argument}=origin(',
    f'    name={source.name!r},',
    f'    sha256={rendered_hash!r},',
    f'    url={source.url!r},',
  ]
  if source.urls:
    lines.append(f'    urls={source.urls!r},')
  if source.method != 'url-fetch':
    lines.append(f'    method={source.method!r},')
  if source.commit is not None:
    lines.append(f'    commit={source.commit!r},')
  if source.recursive:
    lines.append('    recursive=True,')
  if source.directory:
    lines.append('    directory=True,')
  if source.submodules:
    lines.append('    submodules=True,')
  lines.append('  ),')
  return lines


def render_package(
  value: Package,
  *,
  dependency_modules: tuple[str | BuiltinDependency, ...] = (),
) -> str:
  '''Render a converted package as a Python module.'''
  source = value.source
  fixed_origin = value.fixed_origin
  if source is None and fixed_origin is None:
    raise NixConversionError(f'{value.name}: generated package has no source')
  symbol = ''
  build_system = None
  if fixed_origin is None:
    symbol_candidate = build_system_symbol(value.build_system)
    if symbol_candidate is None:
      raise NixConversionError(
        f'{value.name}: unsupported build system: {value.build_system.name}'
      )
    symbol = symbol_candidate
    build_system = value.build_system
  skipped_check = (
    build_system is not None
    and value.phases is not None
    and 'check' in build_system.phases.names()
    and value.phases == build_system.phases.skip('check')
  )
  if value.phases is not None and not skipped_check:
    raise NixConversionError(f'{value.name}: unsupported phase override')
  variable = nix_module_name(value.name)
  lines = [
    '# Generated by tools/nix_import.py; do not edit.',
    'from __future__ import annotations',
    '',
  ]
  if value.env or value.configure_flags or value.make_flags or value.install_flags:
    lines.append('from sods.core.text import Text')
  if value.env:
    lines.append('from sods.core.values import Map')
  if symbol:
    lines.append(f'from sods.pkgs.buildsystems import {symbol}')
  lines += [
    'from sods.pkgs.origin import origin',
    'from sods.pkgs.package import package',
  ]
  input_variables: list[str] = []
  for dependency in dependency_modules:
    if isinstance(dependency, BuiltinDependency):
      if dependency.variable not in input_variables:
        lines.append(f'from sods.pkgs import {dependency.variable}')
      input_variables.append(dependency.variable)
    else:
      lines.append(f'from sods_packages.imported.{dependency} import {dependency}')
      input_variables.append(dependency)
  lines += [
    '',
    f'{variable} = package(',
    f'  name={value.name!r},',
    f'  version={value.version!r},',
  ]
  if fixed_origin is not None:
    lines += _render_origin(fixed_origin, 'fixed_origin')
  else:
    assert source is not None
    lines += _render_origin(source, 'source')
    lines.append(f'  build_system={symbol},')
  if skipped_check:
    lines.append(f"  phases={symbol}.phases.skip('check'),")
  if value.outputs != ('out',):
    lines.append(f'  outputs={value.outputs!r},')
  if value.source_root:
    lines.append(f'  source_root={value.source_root!r},')
  if value.configure_flags:
    lines.append('  configure_flags=(')
    for flag in value.configure_flags:
      lines.append(f'    Text({flag.value!r}),')
    lines.append('  ),')
  if value.make_flags:
    lines.append('  make_flags=(')
    for flag in value.make_flags:
      lines.append(f'    Text({flag.value!r}),')
    lines.append('  ),')
  if value.install_flags:
    lines.append('  install_flags=(')
    for flag in value.install_flags:
      lines.append(f'    Text({flag.value!r}),')
    lines.append('  ),')
  if value.env:
    lines.append('  env=Map(')
    lines.append('    (')
    for key, text in value.env.items():
      lines.append(f'      ({key!r}, Text({text.value!r})),')
    lines.append('    )')
    lines.append('  ),')
  if input_variables:
    lines.extend(
      ['  inputs=(', *(f'    {module},' for module in input_variables), '  ),']
    )
  if fixed_origin is None:
    lines.append('  impure_host_toolchain=True,')
  if value.license_free is not None:
    lines.append(f'  license_free={value.license_free!r},')
  lines += [
    f'  synopsis={value.synopsis!r},',
    f'  home_page={value.home_page!r},',
    f'  license={value.license!r},',
    ')',
    '',
  ]
  return '\n'.join(lines)


def evaluate_nix_package(
  attr: str,
  nixpkgs_rev: str,
  *,
  repo_root: Path,
  nix_bin: str = 'nix',
  timeout: float = 300.0,
) -> dict[str, Any]:
  '''Evaluate one Nixpkgs attribute through ``imports/nix/eval-package.nix``.'''
  if not _TARGET_RE.fullmatch(attr):
    raise NixImportError(f'invalid nix attribute path: {attr!r}')
  if not _REV_RE.fullmatch(nixpkgs_rev):
    raise NixImportError(f'invalid nixpkgs revision: {nixpkgs_rev!r}')
  expression_path = (repo_root / 'imports' / 'nix' / 'eval-package.nix').resolve()
  config_root = attr.split('.', 1)[0]
  target_license_flag = (
    ''
    if config_root in {'android_sdk', 'nvidia', 'dyalog'}
    else (
      # Nixpkgs recipes gate evaluation on either spelling of the license
      # acceptance flag; accept both so the metadata can be extracted.
      f'{json.dumps(config_root)} = '
      '{ acceptLicense = true; accept_license = true; }; '
    )
  )
  expression = (
    'let pkgs = import (builtins.getFlake '
    f'"github:NixOS/nixpkgs/{nixpkgs_rev}") '
    '{ config = { lib, ... }: { '
    'allowUnfree = true; allowBroken = true; '
    'allowInsecurePredicate = _: true; '
    'allowUnsupportedSystem = true; '
    'handleEvalIssue = reason: msg: true; '
    'problems.matchers = lib.mkForce [ ]; '
    # Some unfree packages gate evaluation on their own license flag in
    # addition to allowUnfree; accept them so their metadata can be extracted.
    'android_sdk.accept_license = true; '
    'nvidia.acceptLicense = true; '
    'dyalog.acceptLicense = true; '
    'segger-jlink.acceptLicense = true; '
    f'{target_license_flag}}}; }}; '
    f'extract = import {json.dumps(str(expression_path))}; '
    f'attr = {json.dumps(attr)}; '
    f'attrPath = pkgs.lib.splitString "." {json.dumps(attr)}; '
    'pkg = pkgs.lib.attrByPath attrPath null pkgs; '
    f'in if pkg == null then throw "nix package not found: {attr}" '
    'else extract { pkgs = pkgs; pkg = pkg; attr = attr; }'
  )
  command = [
    nix_bin,
    'eval',
    '--json',
    '--impure',
    '--extra-experimental-features',
    'nix-command flakes',
    '--expr',
    expression,
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      check=True,
      timeout=timeout,
      env={
        **os.environ,
        'SODS_REPO_ROOT': str(repo_root.resolve()),
      },
    )
  except FileNotFoundError as error:
    raise NixImportError(f'nix is not installed: {nix_bin}') from error
  except subprocess.TimeoutExpired as error:
    raise NixImportError(f'nix eval timed out for {attr}') from error
  except subprocess.CalledProcessError as error:
    detail = error.stderr.decode('utf-8', 'replace').strip()
    missing = unknown_attribute_failure(attr, detail)
    if missing is not None:
      raise NixUnknownAttributeError(missing) from error
    raise NixImportError(
      f'nix eval failed for {attr}: {detail or error.returncode}'
    ) from error
  try:
    payload = json.loads(completed.stdout.decode('utf-8'))
  except (UnicodeDecodeError, ValueError) as error:
    raise NixImportError(f'invalid nix eval output for {attr}: {error}') from error
  if not isinstance(payload, dict):
    raise NixImportError(f'nix eval for {attr} did not return an object')
  warning = completed.stderr.decode('utf-8', 'replace')
  for old, new in _RENAME_WARNING_RE.findall(warning):
    if old == attr:
      payload['aliasOf'] = new
      break
  return payload


def list_nixpkgs_packages(
  nixpkgs_rev: str,
  *,
  repo_root: Path,
  system: str = 'x86_64-linux',
  nix_bin: str = 'nix',
  timeout: float = 600.0,
) -> list[str]:
  '''Enumerate top-level derivation attributes in the pinned Nixpkgs.'''
  if not _REV_RE.fullmatch(nixpkgs_rev):
    raise NixImportError(f'invalid nixpkgs revision: {nixpkgs_rev!r}')
  if not re.fullmatch(r'[a-z0-9_-]+', system):
    raise NixImportError(f'invalid Nix system: {system!r}')
  expression = (
    'let flake = builtins.getFlake '
    f'"github:NixOS/nixpkgs/{nixpkgs_rev}"; '
    f'pkgs = flake.legacyPackages.{system}; '
    'names = builtins.attrNames pkgs; '
    'keep = name: let result = builtins.tryEval ('
    'let value = pkgs.${name}; in builtins.isAttrs value '
    '&& (value.type or "") == "derivation"); '
    'in result.success && result.value; '
    'in builtins.filter keep names'
  )
  command = [
    nix_bin,
    'eval',
    '--json',
    '--impure',
    '--extra-experimental-features',
    'nix-command flakes',
    '--expr',
    expression,
  ]
  try:
    completed = subprocess.run(
      command, capture_output=True, check=True, timeout=timeout
    )
  except FileNotFoundError as error:
    raise NixImportError(f'nix is not installed: {nix_bin}') from error
  except subprocess.TimeoutExpired as error:
    raise NixImportError('nix eval timed out listing packages') from error
  except subprocess.CalledProcessError as error:
    detail = error.stderr.decode('utf-8', 'replace').strip()
    raise NixImportError(
      f'nix eval failed listing packages: {detail or error.returncode}'
    ) from error
  try:
    payload = json.loads(completed.stdout.decode('utf-8'))
  except (UnicodeDecodeError, ValueError) as error:
    raise NixImportError(f'invalid package list output: {error}') from error
  if not isinstance(payload, list):
    raise NixImportError('invalid package list output: expected a list')
  names = [
    item for item in payload if isinstance(item, str) and _TARGET_RE.fullmatch(item)
  ]
  if len(names) != len(payload):
    raise NixImportError('invalid package list output: bad attribute names')
  return sorted(set(names))
