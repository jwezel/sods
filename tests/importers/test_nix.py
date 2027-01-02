from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from sods.core.hashing import Hash, HashAlgorithm
from sods.importers.nix import (
  BuiltinDependency,
  NixConversionError,
  NixImportError,
  NixNotAPackageError,
  NixSourceUnavailableError,
  NixUnavailableError,
  NixUnknownAttributeError,
  evaluate_nix_package,
  list_nixpkgs_packages,
  package_from_nix,
  render_package,
)

REPO_ROOT = Path(__file__).parents[2]
SHA_HEX = 'a' * 64
REV = 'b' * 40


def test_eval_package_nix_follows_wrapper_sources() -> None:
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'hasFetchableSource = value:' in expression
  assert 'packageWithSourceDepth = depth: value:' in expression
  assert 'packageWithSource = value: packageWithSourceDepth 4 value;' in expression
  assert (
    'else if value ? unwrapped then packageWithSourceDepth (depth - 1) value.unwrapped'
    in (expression)
  )
  assert 'isCompilerWrapper = value:' in expression
  assert (
    'else if isCompilerWrapper value && builtins.isAttrs value.cc then' in expression
  )
  assert 'if hasFetchableSource resolved then resolved else value' in expression
  assert 'compilerPackage =' in expression
  assert 'then metadataFor attr compilerPackage' in expression
  assert (
    'else if value ? unresholved then packageWithSourceDepth (depth - 1) value.unresholved'
    in (expression)
  )
  assert 'else if (value ? paths) && builtins.isList value.paths' in expression
  assert '&& !(isBundlerEnv value)' in (expression)
  assert 'storePathSource = value:' in expression
  assert 'sourceOf = item:' in expression
  assert 'else if builtins.isString item then storePathSource item' in (expression)
  assert 'else if value ? originalSrc then value // { src = value.originalSrc; }' in (
    expression
  )
  assert 'doCheck = effective.doCheck or true;' in expression
  assert 'dontInstallFonts = effective.dontInstallFonts or false;' in expression
  assert 'dontInstallWebfonts = effective.dontInstallWebfonts or false;' in expression
  assert 'staticFlags = name:' in expression
  assert 'raw = effective.${name} or [ ];' in expression
  assert 'placeholders = map builtins.placeholder (' in expression
  assert 'hasPlaceholder = item:' in expression
  assert 'builtins.filter (item: !(hasPlaceholder item)) (' in expression
  assert 'normalize = item:' in expression
  assert 'configureFlags = staticFlags "configureFlags";' in expression
  assert 'cmakeFlags = staticFlags "cmakeFlags";' in expression
  assert 'mesonFlags = staticFlags "mesonFlags";' in expression
  assert 'makeFlags = staticFlags "makeFlags";' in expression
  assert 'installFlags = staticFlags "installFlags";' in expression
  assert '[ (builtins.placeholder "out") ]' in expression
  assert '[ "@OUT@" ]' in expression
  assert 'staticString = name:' in expression
  assert 'raw = effective.${name} or "";' in expression
  assert 'cmakeDir = staticString "cmakeDir";' in expression
  assert 'cmakeBuildDir = staticString "cmakeBuildDir";' in expression
  assert 'dontUseCmakeBuildDir = effective.dontUseCmakeBuildDir or false;' in expression
  assert 'cmakeDir = cmakeDir;' in expression
  assert 'cmakeBuildDir = cmakeBuildDir;' in expression
  assert 'dontUseCmakeBuildDir = dontUseCmakeBuildDir;' in expression
  assert 'configureFlags = configureFlags;' in expression
  assert 'cmakeFlags = cmakeFlags;' in expression
  assert 'mesonFlags = mesonFlags;' in expression
  assert 'makeFlags = makeFlags;' in expression
  assert 'installFlags = installFlags;' in expression
  assert '(effective ? src) && effective.src != null' in expression
  assert 'else if effective ? srcs then effective.srcs' in expression
  assert 'selectFetchableSource = value:' in expression
  assert (
    'src = if builtins.isList rawSrc then selectFetchableSource rawSrc else rawSrc;'
    in (expression)
  )
  assert 'isFixedOutputFetch = value:' in expression
  assert 'jarSource =' in expression
  assert 'srcJarSource =' in expression
  assert 'jarWrapperUnpacks =' in expression
  assert 'isJarPackage = jarSource != null && jarWrapperUnpacks;' in expression
  assert 'else if (value ? jar)' in expression
  assert 'else if jarSource != null then jarSource' in expression
  assert 'else if effective ? buildCommand then effective' in expression
  assert 'isFetchOnly = src == null && isFixedOutputFetch effective;' in expression
  assert 'submodules = sourceMetadata.fetchSubmodules or false;' in expression
  assert 'if isFetchOnly then "fetchurl"' in expression
  assert 'else if isJarPackage then "jar"' in expression
  assert 'if hasInput "cmake" then "cmake"' in expression
  assert 'else if (effective ? cargoDeps) then "cargo"' in expression
  assert 'else if hasInput "meson" || hasInput "ninja" then "meson"' in expression
  assert 'hasInput "installFonts"' in expression
  assert 'hasInput "install-fonts-hook" || fontInstallPhase then "fonts"' in (
    expression
  )
  assert 'fontInstallPhase =' in expression
  assert 'builtins.split "share/fonts"' in expression
  assert 'hasInput "python3"' in expression
  assert 'hasInput "setuptools"' in expression
  assert 'buildSystemInputs =' in expression
  assert 'buildSystemNames = map (x: x.pname or x.name or "") buildSystemInputs;' in (
    expression
  )
  assert '|| buildSystemNames != [ ]' in expression
  assert 'resolvedUrls = resolvedUrls;' in expression
  assert 'mirrors.nix' in expression
  assert (
    'isFetchUrl = url: builtins.match "(https?|ftp)://.*" url != null;' in expression
  )
  assert 'dependencyGraph = builtins.listToAttrs' in expression
  assert 'builtins.genericClosure' in expression
  # Propagated inputs of direct dependencies join the dependent's inputs.
  assert 'propagatedOf = value:' in expression
  assert '(value.propagatedBuildInputs or [ ])' in expression
  assert '(value.propagatedNativeBuildInputs or [ ])' in expression
  assert 'expanded = builtins.genericClosure {' in expression
  assert 'fetchable = value:' in expression
  assert '((src ? url) || (src.urls or [ ]) != [ ])' in expression
  assert '((src.outputHash or "") != "")' in expression
  assert 'wrapped = if src == null then null else sourceLeaf src 4;' in expression
  assert 'else wrapperSourceHash wrapped;' in expression
  assert 'wrappedHash != null' in expression
  assert 'platforms = builtins.filter builtins.isString (meta.platforms or [ ]);' in (
    expression
  )
  assert (
    'availableOnHost = pkgs.lib.meta.availableOn pkgs.stdenv.hostPlatform package;'
    in expression
  )
  assert 'availableOnHost = availableOnHost;' in expression
  assert 'packageKind = packageKind;' in expression
  assert 'isStdenv =' in expression
  assert 'if isStdenv then "stdenv"' in expression
  assert 'isSetupHook =' in expression
  assert 'nix-support/setup-hook' in expression
  assert 'else if isSetupHook' in expression
  assert 'sourceLeaf = value: depth:' in expression
  assert 'isTransformedSource = value:' in expression
  assert 'sourceTransformed rawSrc 4 then "patched"' in expression
  assert 'sourceRoot = sourceRoot;' in expression
  assert 'sourceRootFromPostUnpack = sourceRootFromPostUnpack;' in expression
  assert 'postPatchSourceRoot =' in expression
  assert 'postUnpackSourceRoot =' in expression
  assert r'sourceRoot\\+=' in expression
  assert 'builtins.match' in expression
  assert '[[:space:]]*(pushd[[:space:]]+|cd[[:space:]]+)' in expression
  assert 'declaredSourceRoot = effective.sourceRoot or "";' in expression
  assert 'declaredSourceRoot != ""' in expression
  assert 'hasPyproject = (effective.pyproject or false) == true;' in expression
  assert '|| hasPyproject' in expression
  assert 'fixedOutputHashFromDrv = drvPath:' in expression
  assert 'fixedOutputUrlsFromDrv = drvPath:' in expression
  assert 'wrapperSource = value:' in expression
  assert 'else if value ? buildCommand then' in expression
  assert 'wrapperSourceHash = value:' in expression
  assert 'sourceMetadata =' in expression
  assert 'if sourceMetadata == null then null' in expression
  assert 'sourceReason = sourceReason;' in expression
  assert 'builtins.isList value && builtins.any localSource value' in expression
  assert 'configureScript =' in expression
  assert 'raw = effective.configureScript or "";' in expression
  assert 'else if builtins.isAttrs raw then' in expression
  assert (
    'else if builtins.match "\\\\./Configure( .*)?" configureScript != null then "openssl"'
    in expression
  )
  assert 'else if (effective ? perlModule) then "perl"' in expression


def test_eval_package_nix_skips_forcing_unavailable_packages() -> None:
  '''An unavailable package reports its platforms without forcing its recipe.'''
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert (
    'if !(pkgs.lib.meta.availableOn pkgs.stdenv.hostPlatform pkg) then unavailableMetadata'
    in expression
  )
  assert 'unavailableMetadata =' in expression
  assert 'safeText = value:' in expression
  assert 'result = builtins.tryEval (meta.platforms or [ ]);' in expression
  assert 'availableOnHost = false;' in expression
  assert 'dependencyGraph = { };' in expression
  assert 'drvPath = "";' in expression


def test_eval_package_nix_detects_local_recipe_files_as_sources() -> None:
  '''Recipes that copy in-tree Nixpkgs files have a local, unfetchable source.'''
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'localPathInString = value:' in expression
  assert 'context = builtins.getContext value;' in expression
  assert 'path: context.${path}.path or false' in expression
  assert 'recipePhaseFields = [' in expression
  assert '"installPhase"' in expression
  assert 'localRecipeSource = builtins.any (' in expression
  assert 'result.success && result.value' in expression
  assert 'else if localRecipeSource then "local"' in expression


def test_eval_package_nix_does_not_treat_gem_dependencies_as_package_sources() -> None:
  '''A Ruby bundler environment has no source of its own.'''
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'isBundlerEnv = value:' in expression
  assert '&& (value ? gems)' in expression
  assert '&& builtins.isAttrs value.gems' in expression
  assert '&& ((value ? bundler) || (value ? gemType) || (value ? wrappedRuby));' in (
    expression
  )
  assert 'if isBundlerEnv value then null' in expression
  assert 'else if (value ? paths) && builtins.isList value.paths' in expression
  assert '&& !(isBundlerEnv value)' in expression


def test_eval_package_nix_follows_lazy_derivation_internals() -> None:
  '''A lib.lazyDerivation plugin aggregator hides the build recipe in internals.'''
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'else if (value ? internals)' in expression
  assert '&& builtins.isAttrs value.internals' in expression
  assert '&& (value.internals ? rawPackage)' in expression
  assert '&& builtins.isAttrs value.internals.rawPackage' in expression
  assert (
    'then packageWithSourceDepth (depth - 1) value.internals.rawPackage' in expression
  )
  assert 'attr = effective.pname or effective.name or "";' in expression
  assert 'name = effective.name or "";' in expression
  assert 'pname = effective.pname or "";' in expression
  assert 'version = effective.version or "";' in expression


def test_eval_package_nix_resolves_sibling_wrapper_sources() -> None:
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'stripSuffix = suffix: value:' in expression
  assert 'siblingCandidates = attr: pname:' in expression
  assert '(stripSuffix "-with-plugins" attr)' in expression
  assert '(stripSuffix "-with-plugins" pname)' in expression
  assert '(stripSuffix "-with-extensions" attr)' in expression
  assert '(stripSuffix "-with-extensions" pname)' in expression
  assert 'siblingPackage = attr: value:' in expression
  assert 'siblingPackageSets = [ pkgs.python3Packages ];' in expression
  assert 'loadSibling = set: name:' in expression
  assert 'metadataFor = attr: package:' in expression


def test_eval_package_nix_recovers_meta_from_spliced_dependency_scopes() -> None:
  '''Spliced dependencies lose license meta; recover it from the same drv.'''
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'completeMetaSets = builtins.filter builtins.isAttrs [' in expression
  assert '(pkgs.qt6 or null)' in expression
  assert 'safeEval =' in expression
  assert 'completeMeta =' in expression
  assert '!(raw ? license) && !(raw ? description) && !(raw ? homepage);' in (
    expression
  )
  assert 'sameDerivation =' in expression
  assert (
    'if stripped && matches != [ ] then (builtins.head matches).meta else raw;'
    in (expression)
  )
  assert 'meta = completeMeta package;' in expression


def test_eval_package_nix_follows_run_command_wrapper_packages() -> None:
  '''A runCommand wrapper exposes the real package's source and hash.'''
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'inputDrvPaths = drvPath:' in expression
  assert 'fetchSourceFromDrv = drvPath:' in expression
  assert 'matchesName = path:' in expression
  assert 'stripSuffix "-${name}" base != base' in expression
  assert 'map fetchSourceFromDrv (builtins.filter matchesName drvPaths)' in (expression)
  assert 'else if wrappedSources != [ ] then builtins.head wrappedSources' in (
    expression
  )
  assert 'else if effective ? buildCommand then effective' in expression


def payload(**overrides: object) -> dict[str, object]:
  data: dict[str, object] = {
    'attr': 'hello',
    'name': 'hello-2.12.3',
    'pname': 'hello',
    'version': '2.12.3',
    'description': 'GNU Hello',
    'homepage': 'https://www.gnu.org/software/hello/',
    'license': 'GPL-3.0-or-later',
    'buildSystem': 'gnu',
    'outputs': ['out'],
    'source': {
      'name': 'hello-2.12.3.tar.gz',
      'url': 'https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz',
      'urls': [],
      'sha256': SHA_HEX,
      'outputHashMode': 'flat',
      'rev': '',
    },
  }
  data.update(overrides)
  return data


def test_package_from_nix_defaults_version_for_versionless_names() -> None:
  '''A helper derivation with only a ``name`` is packaged with version ``0``.'''
  value = package_from_nix(payload(name='helper-tool', pname='', version=''))
  assert value.name == 'helper-tool'
  assert value.version == '0'
  assert value.store_name == 'helper-tool-0'


def test_package_from_nix_uses_derivation_name_for_store_unsafe_version() -> None:
  '''A version with store-unsafe characters follows the derivation name.'''
  value = package_from_nix(
    payload(
      attr='dediprog-sf100',
      name='dediprog-sf100-linux-1.14.21-x',
      pname='dediprog-sf100-linux',
      version='1.14.21,x',
    )
  )
  assert value.name == 'dediprog-sf100-linux'
  assert value.version == '1.14.21-x'
  assert value.store_name == 'dediprog-sf100-linux-1.14.21-x'


def test_package_from_nix_uses_derivation_name_for_store_unsafe_pname() -> None:
  '''A flake-style ``pname`` with a slash falls back to the derivation name.'''
  value = package_from_nix(
    payload(
      attr='nix-community/composer-local-repo-plugin',
      name='nix-community-composer-local-repo-plugin-1.1.0',
      pname='nix-community/composer-local-repo-plugin',
      version='1.1.0',
    )
  )
  assert value.name == 'nix-community-composer-local-repo-plugin'
  assert value.version == '1.1.0'
  assert value.store_name == 'nix-community-composer-local-repo-plugin-1.1.0'


def test_package_from_nix_builds_a_url_fetch_package() -> None:
  value = package_from_nix(payload())
  assert value.name == 'hello'
  assert value.version == '2.12.3'
  assert value.source is not None
  assert value.source.name == 'hello-2.12.3.tar.gz'
  assert value.source.url == 'https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz'
  assert value.source.sha256 == Hash.from_hex(SHA_HEX)
  assert value.build_system.name == 'gnu-build-system'
  assert value.impure_host_toolchain is True
  assert value.synopsis == 'GNU Hello'
  assert value.home_page == 'https://www.gnu.org/software/hello/'
  assert value.license == 'GPL-3.0-or-later'


def test_package_from_nix_imports_fixed_output_fetchurl_packages() -> None:
  original = payload(
    attr='all-cabal-hashes',
    name='all-cabal-hashes-16fcaf0',
    pname='all-cabal-hashes',
    version='16fcaf0',
    buildSystem='fetchurl',
    source={
      'name': 'all-cabal-hashes-16fcaf0',
      'url': (
        'https://github.com/commercialhaskell/all-cabal-hashes/archive/'
        '16fcaf02df20067273e11bf29e352900483d788c.tar.gz'
      ),
      'urls': [],
      'sha256': SHA_HEX,
      'outputHashAlgo': 'sha256',
      'outputHashMode': 'flat',
      'rev': '',
    },
  )
  value = package_from_nix(original)
  assert value.source is None
  assert value.fixed_origin is not None
  assert value.fixed_origin.sha256 == Hash.from_hex(SHA_HEX)
  url = value.fixed_origin.url
  assert url is not None and url.endswith('.tar.gz')
  text = render_package(value)
  assert 'nix_all_cabal_hashes = package(' in text
  assert '  fixed_origin=origin(' in text
  assert 'build_system=' not in text
  assert 'impure_host_toolchain=' not in text


def test_package_from_nix_accepts_raw_fetchurl_metadata() -> None:
  original = payload(
    attr='all-cabal-hashes',
    name='all-cabal-hashes-16fcaf0',
    pname='all-cabal-hashes',
    version='16fcaf0',
    buildSystem='fetchurl',
    source=None,
    url='https://example.test/all-cabal-hashes.tar.gz',
    urls=['https://example.test/all-cabal-hashes.tar.gz'],
    outputHash=SHA_HEX,
    outputHashAlgo='sha256',
    outputHashMode='flat',
  )
  value = package_from_nix(original)
  assert value.fixed_origin is not None
  assert value.fixed_origin.url == 'https://example.test/all-cabal-hashes.tar.gz'
  assert value.fixed_origin.sha256 == Hash.from_hex(SHA_HEX)


def test_package_from_nix_supports_jar_packages() -> None:
  original = payload(
    attr='junixsocket-common',
    name='com_kohlschutter_junixsocket_junixsocket-common-2.11.1',
    pname='com_kohlschutter_junixsocket_junixsocket-common',
    version='2.11.1',
    buildSystem='jar',
    source={
      'name': 'com_kohlschutter_junixsocket_junixsocket-common-2.11.1.jar',
      'url': (
        'https://repo1.maven.org/maven2/com/kohlschutter/junixsocket/'
        'junixsocket-common/2.11.1/junixsocket-common-2.11.1.jar'
      ),
      'urls': [],
      'sha256': SHA_HEX,
      'outputHashAlgo': 'sha256',
      'outputHashMode': 'flat',
      'rev': '',
    },
  )
  value = package_from_nix(original)
  assert value.build_system.name == 'jar-build-system'
  text = render_package(value)
  assert 'from sods.pkgs.buildsystems import jar_build_system' in text
  assert '  build_system=jar_build_system,' in text


def test_package_from_nix_preserves_multiple_outputs() -> None:
  value = package_from_nix(payload(outputs=['out', 'doc']))
  assert value.outputs == ('out', 'doc')
  assert "  outputs=('out', 'doc')," in render_package(value)


def test_package_from_nix_passes_font_install_flags() -> None:
  value = package_from_nix(
    payload(
      buildSystem='fonts',
      dontInstallFonts=True,
      dontInstallWebfonts=True,
    )
  )
  assert value.env.get('dontInstallFonts') is not None
  assert value.env['dontInstallWebfonts'].value == '1'
  text = render_package(value)
  assert 'from sods.core.text import Text' in text
  assert 'from sods.core.values import Map' in text
  assert "('dontInstallFonts', Text('1'))," in text
  assert "('dontInstallWebfonts', Text('1'))," in text


def test_package_from_nix_passes_static_configure_flags() -> None:
  value = package_from_nix(
    payload(
      configureFlags=[
        '--with-fontrootdir=$(out)/share/fonts/X11',
        '--disable-docs',
      ]
    )
  )
  assert [flag.value for flag in value.configure_flags] == [
    '--with-fontrootdir=@OUT@/share/fonts/X11',
    '--disable-docs',
  ]
  text = render_package(value)
  assert 'from sods.core.text import Text' in text
  assert 'from sods.core.values import Map' not in text
  assert (
    '  configure_flags=(\n'
    "    Text('--with-fontrootdir=@OUT@/share/fonts/X11'),\n"
    "    Text('--disable-docs'),\n"
    '  ),\n'
  ) in text


def test_package_from_nix_records_license_free_flag() -> None:
  value = package_from_nix(payload(licenseFree=False))
  assert value.license_free is False
  text = render_package(value)
  assert '  license_free=False,\n' in text


def test_package_from_nix_passes_static_make_flags() -> None:
  value = package_from_nix(
    payload(
      makeFlags=[
        'PREFIX=@OUT@',
        'BASEDIR=@OUT@',
        'CFLAGS=-O2',
        'PATH=/nix/store/abc-tool/bin',
      ],
    )
  )
  assert [flag.value for flag in value.make_flags] == [
    'PREFIX=@OUT@',
    'BASEDIR=@OUT@',
    'CFLAGS=-O2',
  ]
  text = render_package(value)
  assert (
    '  make_flags=(\n'
    "    Text('PREFIX=@OUT@'),\n"
    "    Text('BASEDIR=@OUT@'),\n"
    "    Text('CFLAGS=-O2'),\n"
    '  ),\n'
  ) in text


def test_package_from_nix_drops_flags_with_unresolved_build_variables() -> None:
  value = package_from_nix(
    payload(
      makeFlags=[
        'SHELL=bash',
        'HOSTCC:=$(CC_FOR_BUILD)',
        'HOSTCXX:=${CXX_FOR_BUILD}',
        'HOST_LFS_CFLAGS=-D_FILE_OFFSET_BITS=64',
      ],
      configureFlags=['--bindir=$(dev)/bin', '--disable-docs'],
    )
  )
  assert [flag.value for flag in value.make_flags] == [
    'SHELL=bash',
    'HOST_LFS_CFLAGS=-D_FILE_OFFSET_BITS=64',
  ]
  assert [flag.value for flag in value.configure_flags] == ['--disable-docs']


def test_package_from_nix_passes_static_install_flags() -> None:
  value = package_from_nix(
    payload(
      buildSystem='gnu',
      installFlags=['sysconfdir=$(out)/etc', 'DOCDIR=${out}/share/doc'],
    )
  )
  assert [flag.value for flag in value.install_flags] == [
    'sysconfdir=@OUT@/etc',
    'DOCDIR=@OUT@/share/doc',
  ]
  text = render_package(value)
  assert (
    '  install_flags=(\n'
    "    Text('sysconfdir=@OUT@/etc'),\n"
    "    Text('DOCDIR=@OUT@/share/doc'),\n"
    '  ),\n'
  ) in text


def test_package_from_nix_passes_static_meson_and_cmake_flags() -> None:
  meson = package_from_nix(
    payload(
      buildSystem='meson',
      mesonFlags=['-Dtests=false', '-Dfake=$(out)/share/fake'],
      configureFlags=['--ignored-by-meson'],
    )
  )
  assert [flag.value for flag in meson.configure_flags] == [
    '-Dtests=false',
    '-Dfake=@OUT@/share/fake',
  ]
  cmake = package_from_nix(
    payload(
      buildSystem='cmake',
      cmakeFlags=['-DBUILD_TESTING=OFF'],
      configureFlags=['--ignored-by-cmake'],
    )
  )
  assert [flag.value for flag in cmake.configure_flags] == ['-DBUILD_TESTING=OFF']
  assert 'configure_flags=(' in render_package(cmake)


def test_package_from_nix_skips_store_path_configure_flags() -> None:
  value = package_from_nix(
    payload(
      configureFlags=[
        '--with-xkb-dir=/nix/store/abc-xkeyboard/share/X11/xkb',
        '--disable-x',
      ]
    )
  )
  assert [flag.value for flag in value.configure_flags] == ['--disable-x']


def test_package_from_nix_skips_placeholder_path_configure_flags() -> None:
  # ``builtins.placeholder "out"`` paths have no Nix string context, so the
  # evaluator keeps them; they point at no store path and must be dropped.
  value = package_from_nix(
    payload(
      configureFlags=[
        '-Dsysconfdir_install=/02qcpld1y6xhs5gz9bchpxaw0xdhmsp5dv88lh25r2ss44kh8dxz/etc',
        '--bindir=/02qcpld1y6xhs5gz9bchpxaw0xdhmsp5dv88lh25r2ss44kh8dxz/bin',
        '-Dsysconfdir_root=@OUT@/etc',
        '-Dtests=false',
      ]
    )
  )
  assert [flag.value for flag in value.configure_flags] == [
    '-Dsysconfdir_root=@OUT@/etc',
    '-Dtests=false',
  ]


def test_package_from_nix_applies_source_root() -> None:
  value = package_from_nix(payload(sourceRoot='source/server'))
  assert value.source_root == 'server'
  assert "  source_root='server'," in render_package(value)


def test_package_from_nix_strips_default_source_root() -> None:
  value = package_from_nix(payload(sourceRoot='hello-2.12.3'))
  assert value.source_root == ''
  assert 'source_root=' not in render_package(value)


def test_package_from_nix_keeps_post_unpack_subdirectory() -> None:
  value = package_from_nix(payload(sourceRoot='source', sourceRootFromPostUnpack=True))
  assert value.source_root == 'source'
  assert "  source_root='source'," in render_package(value)


def test_package_from_nix_rejects_parent_source_root() -> None:
  with pytest.raises(NixConversionError, match='sourceRoot'):
    package_from_nix(payload(sourceRoot='source/../escape'))


def test_package_from_nix_applies_cmake_dir_as_source_root() -> None:
  '''Nixpkgs ``cmakeDir`` below a build dir selects the CMake source root.'''
  value = package_from_nix(
    payload(
      buildSystem='cmake',
      cmakeDir='../build/cmake',
      cmakeBuildDir='build-dist',
      cmakeFlags=['-DLZ4_BUILD_LEGACY_LZ4C=OFF'],
    )
  )
  assert value.source_root == 'build/cmake'
  assert "  source_root='build/cmake'," in render_package(value)


def test_package_from_nix_combines_source_root_and_cmake_dir() -> None:
  '''``cmakeDir`` is resolved relative to the unpacked source root.'''
  value = package_from_nix(
    payload(
      buildSystem='cmake',
      sourceRoot='source/sub',
      cmakeDir='../cmake',
      cmakeBuildDir='build',
    )
  )
  assert value.source_root == 'sub/cmake'


def test_package_from_nix_keeps_source_root_for_default_cmake_dir() -> None:
  '''A default cmake build leaves the source root unchanged.'''
  value = package_from_nix(payload(buildSystem='cmake'))
  assert value.source_root == ''
  assert 'source_root=' not in render_package(value)


def test_package_from_nix_uses_source_root_for_in_tree_cmake_build() -> None:
  '''``dontUseCmakeBuildDir`` resolves ``cmakeDir`` from the source root.'''
  value = package_from_nix(
    payload(buildSystem='cmake', dontUseCmakeBuildDir=True, cmakeDir='cmake')
  )
  assert value.source_root == 'cmake'


def test_package_from_nix_ignores_cmake_dir_for_other_build_systems() -> None:
  '''``cmakeDir`` only selects the source root of cmake recipes.'''
  value = package_from_nix(payload(cmakeDir='../build/cmake'))
  assert value.source_root == ''


def test_package_from_nix_rejects_escaping_cmake_dir() -> None:
  with pytest.raises(NixConversionError, match='cmakeDir'):
    package_from_nix(payload(buildSystem='cmake', cmakeDir='../../escape'))


def test_package_from_nix_skips_check_when_nix_disables_it() -> None:
  value = package_from_nix(payload(doCheck=False))
  assert value.phases == value.build_system.phases.skip('check')
  assert "  phases=gnu_build_system.phases.skip('check')," in render_package(value)


def test_package_from_nix_runs_check_by_default() -> None:
  value = package_from_nix(payload())
  assert value.phases is None
  assert 'phases=' not in render_package(value)


def test_package_from_nix_skips_check_for_out_of_tree_gnu_builds() -> None:
  value = package_from_nix(payload(buildSystem='gnu-out-of-tree', doCheck=False))
  assert value.build_system.name == 'gnu-out-of-tree-build-system'
  assert value.phases == value.build_system.phases.skip('check')
  text = render_package(value)
  assert 'from sods.pkgs.buildsystems import gnu_out_of_tree_build_system' in text
  assert '  build_system=gnu_out_of_tree_build_system,' in text
  assert "  phases=gnu_out_of_tree_build_system.phases.skip('check')," in text


def test_eval_package_nix_detects_out_of_tree_gnu_builds() -> None:
  expression = (REPO_ROOT / 'imports' / 'nix' / 'eval-package.nix').read_text(
    encoding='utf-8'
  )
  assert 'baseBuildSystem =' in expression
  assert 'preConfigureText = effective.preConfigure or "";' in expression
  assert 'preConfigureContains = needle:' in expression
  assert (
    '(preConfigureContains "mkdir build" || preConfigureContains "mkdir -p build")'
    in expression
  )
  assert 'preConfigureContains "../configure";' in expression
  assert 'if baseBuildSystem == "gnu" && separateBuildDirectory' in expression
  assert 'then "gnu-out-of-tree"' in expression


def test_package_from_nix_openssl_has_no_check_skip() -> None:
  '''The OpenSSL build system has no check phase, so doCheck adds no override.'''
  value = package_from_nix(payload(buildSystem='openssl', doCheck=False))
  assert value.build_system.name == 'openssl-build-system'
  assert value.phases is None
  text = render_package(value)
  assert 'from sods.pkgs.buildsystems import openssl_build_system' in text
  assert 'build_system=openssl_build_system,' in text
  assert 'phases=' not in text


def test_render_package_includes_dependency_inputs() -> None:
  dependency = package_from_nix(
    payload(
      attr='zlib',
      name='zlib-1.3.1',
      pname='zlib',
      version='1.3.1',
    )
  )
  value = package_from_nix(payload(), dependencies=(dependency,))
  assert value.inputs == (dependency,)
  text = render_package(value, dependency_modules=('nix_zlib',))
  assert 'from sods_packages.imported.nix_zlib import nix_zlib' in text
  assert '  inputs=(\n    nix_zlib,\n  ),' in text


def test_render_package_imports_builtin_dependencies_from_sods_pkgs() -> None:
  value = package_from_nix(payload())
  text = render_package(value, dependency_modules=(BuiltinDependency('bash'),))
  assert 'from sods.pkgs import bash' in text
  assert 'from sods_packages.imported' not in text
  assert '  inputs=(\n    bash,\n  ),' in text


def test_package_from_nix_accepts_nix_hash_renderings() -> None:
  expected = Hash.from_hex(SHA_HEX)
  sri = expected.sri()
  renderings = [
    sri.rstrip('='),
    sri.split('-', 1)[1],
  ]
  for hash_text in renderings:
    value = package_from_nix(
      payload(
        source={
          'name': 'hello-2.12.3.tar.gz',
          'url': 'https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz',
          'urls': [],
          'sha256': hash_text,
          'outputHashMode': 'flat',
          'rev': '',
        }
      )
    )
    assert value.source is not None
    assert value.source.sha256 == expected


def test_package_from_nix_accepts_sha512_hashes() -> None:
  digest = Hash.from_hex('b' * 128, HashAlgorithm.SHA512)
  original = payload()
  original['source'] = {
    'name': 'hello-2.12.3.tar.gz',
    'url': 'https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz',
    'urls': [],
    'sha256': digest.sri().split('-', 1)[1],
    'outputHashAlgo': 'sha512',
    'outputHashMode': 'flat',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.sha256 == digest
  assert f'sha256={digest.sri()!r}' in render_package(value)


def test_package_from_nix_accepts_sha1_hashes() -> None:
  digest = Hash.from_hex('c' * 40, HashAlgorithm.SHA1)
  original = payload()
  original['source'] = {
    'name': 'hello-2.12.3.tar.gz',
    'url': 'https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz',
    'urls': [],
    'sha256': digest.hexdigest,
    'outputHashAlgo': 'sha1',
    'outputHashMode': 'flat',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.sha256 == digest
  assert f'sha256={digest.sri()!r}' in render_package(value)


def test_package_from_nix_supports_git_sources() -> None:
  original = payload(
    attr='git-demo',
    name='git-demo-abc123',
    pname='git-demo',
    version='abc123',
  )
  original['source'] = {
    'name': 'git-demo',
    'url': 'https://github.com/example/demo.git',
    'urls': [],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': REV,
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.method == 'git-fetch'
  assert value.source.commit == REV
  assert value.source.recursive is True
  assert value.source.directory is True
  text = render_package(value)
  assert "method='git-fetch'" in text
  assert f"commit='{REV}'" in text


def test_package_from_nix_fetches_git_transport_sources_over_https() -> None:
  original = payload(
    attr='rtmpdump',
    name='rtmpdump-abc123',
    pname='rtmpdump',
    version='abc123',
  )
  original['source'] = {
    'name': 'source',
    'url': 'git://git.ffmpeg.org/rtmpdump',
    'urls': ['git://git.ffmpeg.org/rtmpdump', 'git://mirror.example/rtmpdump'],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': REV,
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.method == 'git-fetch'
  assert value.source.url == 'https://git.ffmpeg.org/rtmpdump'
  assert value.source.urls == ('https://mirror.example/rtmpdump',)
  assert value.source.commit == REV


def test_package_from_nix_supports_git_submodules() -> None:
  original = payload(
    attr='git-demo',
    name='git-demo-abc123',
    pname='git-demo',
    version='abc123',
  )
  original['source'] = {
    'name': 'source',
    'url': 'https://github.com/example/demo.git',
    'urls': [],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': REV,
    'submodules': True,
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.method == 'git-fetch'
  assert value.source.submodules is True
  assert 'submodules=True,' in render_package(value)


def test_package_from_nix_treats_tag_tarballs_as_url_sources() -> None:
  original = payload(
    attr='tagged-tarball',
    name='tagged-tarball-1.5.7-R1',
    pname='tagged-tarball',
    version='1.5.7-R1',
  )
  original['source'] = {
    'name': 'source',
    'url': (
      'https://github.com/example/tagged-tarball/archive/refs/tags/' 'v1.5.7-R1.tar.gz'
    ),
    'urls': [],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': 'refs/tags/v1.5.7-R1',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.method == 'url-fetch'
  assert value.source.commit is None
  assert value.source.recursive is True
  assert value.source.directory is True
  text = render_package(value)
  assert "method='git-fetch'" not in text
  assert 'commit=' not in text


def test_package_from_nix_rejects_nix_build_hooks() -> None:
  hook = payload()
  hook['source'] = None
  hook['packageKind'] = 'hook'
  with pytest.raises(NixNotAPackageError, match='Nix build hook'):
    package_from_nix(hook)


def test_package_from_nix_rejects_nix_stdenv_environments() -> None:
  stdenv = payload()
  stdenv['attr'] = 'stdenv-linux'
  stdenv['name'] = 'stdenv-linux'
  stdenv['pname'] = 'stdenv-linux'
  stdenv['version'] = ''
  stdenv['buildSystem'] = 'unknown'
  stdenv['source'] = None
  stdenv['packageKind'] = 'stdenv'
  with pytest.raises(NixNotAPackageError, match='stdenv build environment'):
    package_from_nix(stdenv)


def test_package_from_nix_reports_local_source_reason() -> None:
  original = payload()
  original['source'] = None
  original['sourceReason'] = 'local'
  with pytest.raises(NixSourceUnavailableError, match='local path'):
    package_from_nix(original)


def test_package_from_nix_reports_patched_source() -> None:
  '''``applyPatches`` wrappers passthru the unpatched hash; reject them.'''
  original = payload()
  original['source'] = None
  original['sourceReason'] = 'patched'
  with pytest.raises(NixSourceUnavailableError, match='applyPatches'):
    package_from_nix(original)


def test_package_from_nix_reports_source_without_url() -> None:
  original = payload()
  original['source'] = {
    'name': 'Balatro.exe',
    'url': None,
    'urls': [],
    'sha256': SHA_HEX,
    'outputHashMode': 'flat',
    'rev': '',
  }
  with pytest.raises(NixSourceUnavailableError, match='no fetchable URL'):
    package_from_nix(original)


def test_package_from_nix_reports_unsupported_url_scheme() -> None:
  original = payload()
  original['source'] = {
    'name': 'bzr-export',
    'url': 'lp:dbus-test-runner',
    'urls': ['lp:dbus-test-runner'],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': '109',
  }
  with pytest.raises(NixSourceUnavailableError, match='unsupported source URL'):
    package_from_nix(original)


def test_package_from_nix_accepts_ftp_sources() -> None:
  original = payload()
  original['source'] = {
    'name': 'sendmail.8.18.2.tar.gz',
    'url': 'ftp://ftp.sendmail.org/pub/sendmail/sendmail.8.18.2.tar.gz',
    'urls': ['ftp://ftp.sendmail.org/pub/sendmail/sendmail.8.18.2.tar.gz'],
    'sha256': SHA_HEX,
    'outputHashMode': 'flat',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert (
    value.source.url == 'ftp://ftp.sendmail.org/pub/sendmail/sendmail.8.18.2.tar.gz'
  )
  assert (
    "url='ftp://ftp.sendmail.org/pub/sendmail/sendmail.8.18.2.tar.gz'"
    in render_package(value)
  )


def test_package_from_nix_supports_recursive_url_sources() -> None:
  original = payload()
  original['source'] = {
    'name': 'source',
    'url': (
      'https://github.com/0xType/0xPropo/releases/download/1.100/' '0xPropo_1_100.zip'
    ),
    'urls': [],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.method == 'url-fetch'
  assert value.source.recursive is True
  assert value.source.directory is True
  text = render_package(value)
  assert 'recursive=True,' in text
  assert 'directory=True,' in text


def test_package_from_nix_uses_sourceforge_snapshots_for_svn_sources() -> None:
  original = payload(
    attr='acme',
    name='acme-0.97-unstable-2021-11-05',
    pname='acme',
    version='0.97-unstable-2021-11-05',
  )
  original['source'] = {
    'name': 'code-0-r323',
    'url': 'svn://svn.code.sf.net/p/acme-crossass/code-0/trunk',
    'urls': ['svn://svn.code.sf.net/p/acme-crossass/code-0/trunk'],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': '323',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.method == 'url-fetch'
  assert value.source.url == (
    'https://sourceforge.net/code-snapshots/svn/a/ac/acme-crossass/'
    'code-0/acme-crossass-code-0-r323-trunk.zip'
  )
  assert value.source.commit is None
  assert value.source.recursive is True
  assert value.source.directory is True


def test_package_from_nix_expands_sourceforge_mirror_urls() -> None:
  original = payload()
  original['source'] = {
    'name': 'source',
    'url': 'mirror://sourceforge/tass64/64tass-1.60.3243-src.zip',
    'urls': ['mirror://sourceforge/tass64/64tass-1.60.3243-src.zip'],
    'sha256': SHA_HEX,
    'outputHashMode': 'recursive',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.url == (
    'https://downloads.sourceforge.net/tass64/64tass-1.60.3243-src.zip'
  )
  assert value.source.urls == (
    'https://prdownloads.sourceforge.net/tass64/64tass-1.60.3243-src.zip',
  )


def test_package_from_nix_expands_gnu_mirror_urls() -> None:
  original = payload()
  original['source'] = {
    'name': 'hello-2.12.3.tar.gz',
    'url': 'mirror://gnu/hello/hello-2.12.3.tar.gz',
    'urls': ['mirror://gnu/hello/hello-2.12.3.tar.gz'],
    'sha256': SHA_HEX,
    'outputHashMode': 'flat',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.url == 'https://ftpmirror.gnu.org/hello/hello-2.12.3.tar.gz'
  assert value.source.urls == ('https://ftp.gnu.org/pub/gnu/hello/hello-2.12.3.tar.gz',)


def test_package_from_nix_uses_nix_resolved_mirror_urls() -> None:
  original = payload()
  original['source'] = {
    'name': 'anthy-9100h.tar.gz',
    'url': 'mirror://osdn/anthy/37536/anthy-9100h.tar.gz',
    'urls': ['mirror://osdn/anthy/37536/anthy-9100h.tar.gz'],
    'resolvedUrls': [
      'https://osdn.dl.osdn.jp/anthy/37536/anthy-9100h.tar.gz',
      'https://osdn.mirror.constant.com/anthy/37536/anthy-9100h.tar.gz',
    ],
    'sha256': SHA_HEX,
    'outputHashMode': 'flat',
    'rev': '',
  }
  value = package_from_nix(original)
  assert value.source is not None
  assert value.source.url == ('https://osdn.dl.osdn.jp/anthy/37536/anthy-9100h.tar.gz')
  assert value.source.urls == (
    'https://osdn.mirror.constant.com/anthy/37536/anthy-9100h.tar.gz',
  )


@pytest.mark.parametrize(
  ('build_system', 'symbol'),
  [
    ('gnu', 'gnu_build_system'),
    ('gnu-out-of-tree', 'gnu_out_of_tree_build_system'),
    ('openssl', 'openssl_build_system'),
    ('perl', 'perl_build_system'),
    ('cmake', 'cmake_build_system'),
    ('fonts', 'font_build_system'),
    ('cargo', 'cargo_build_system'),
    ('meson', 'meson_build_system'),
    ('pyproject', 'pyproject_build_system'),
    ('setuptools', 'setuptools_build_system'),
  ],
)
def test_render_package_imports_the_detected_build_system(
  build_system: str, symbol: str
) -> None:
  value = package_from_nix(payload(buildSystem=build_system))
  text = render_package(value)
  assert 'nix_hello = package(' in text
  assert f'from sods.pkgs.buildsystems import {symbol}' in text
  assert f'build_system={symbol},' in text
  assert 'impure_host_toolchain=True,' in text
  assert "name='hello'," in text


@pytest.mark.parametrize(
  ('overrides', 'message'),
  [
    ({'buildSystem': 'waf'}, 'unsupported build system: waf'),
    ({'buildSystem': ''}, 'unsupported build system: missing'),
    ({'source': None}, 'missing source metadata'),
    (
      {
        'source': {
          'name': 'x',
          'url': 'https://example.test/x.tar.gz',
          'urls': [],
          'sha256': 'not-a-hash',
          'outputHashMode': 'flat',
          'rev': '',
        }
      },
      'invalid source hash',
    ),
    (
      {
        'source': {
          'name': 'x',
          'url': 'file:///tmp/x.tar.gz',
          'urls': [],
          'sha256': SHA_HEX,
          'outputHashMode': 'flat',
          'rev': '',
        }
      },
      'unsupported source URL',
    ),
    (
      {
        'source': {
          'name': 'x',
          'url': 'mirror://example/x.tar.gz',
          'urls': [],
          'sha256': SHA_HEX,
          'outputHashMode': 'flat',
          'rev': '',
        }
      },
      'unsupported mirror site: mirror://example/',
    ),
    (
      {
        'source': {
          'name': 'x',
          'url': 'https://example.test/x.tar.gz',
          'urls': [],
          'sha256': SHA_HEX,
          'outputHashMode': 'unknown',
          'rev': '',
        }
      },
      'unsupported source hash mode: unknown',
    ),
  ],
)
def test_package_from_nix_rejects_unsupported_metadata(
  overrides: dict[str, object], message: str
) -> None:
  with pytest.raises(NixConversionError, match=message):
    package_from_nix(payload(**overrides))


def test_package_from_nix_reports_host_platform_unavailability() -> None:
  with pytest.raises(
    NixUnavailableError, match='not available on the import host'
  ) as ctx:
    package_from_nix(payload(availableOnHost=False, platforms=['aarch64-darwin']))
  assert 'Nixpkgs platforms: aarch64-darwin' in str(ctx.value)


def test_evaluate_nix_package_invokes_nix_with_a_quoted_attr_path(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  calls: list[list[str]] = []

  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    calls.append(command)
    return subprocess.CompletedProcess(
      command, 0, b'{"attr": "hello", "name": "hello-2.12.3"}', b''
    )

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  result = evaluate_nix_package('hello', REV, repo_root=tmp_path)
  assert result['attr'] == 'hello'
  assert calls and calls[0][:3] == ['nix', 'eval', '--json']
  assert REV in calls[0][-1]
  assert 'hello' in calls[0][-1]
  assert calls[0][-1].count('allowUnfree = true') == 1
  assert calls[0][-1].count('allowBroken = true') == 1
  assert calls[0][-1].count('allowUnsupportedSystem = true') == 1
  assert 'allowInsecurePredicate = _: true' in calls[0][-1]
  assert 'allowUnsupportedSystem = true' in calls[0][-1]
  assert 'handleEvalIssue = reason: msg: true' in calls[0][-1]
  assert 'android_sdk.accept_license = true' in calls[0][-1]
  assert 'nvidia.acceptLicense = true' in calls[0][-1]
  assert 'dyalog.acceptLicense = true' in calls[0][-1]
  assert 'segger-jlink.acceptLicense = true' in calls[0][-1]
  assert '"hello" = { acceptLicense = true; accept_license = true; }' in calls[0][-1]
  assert 'problems.matchers = lib.mkForce [ ]' in calls[0][-1]
  assert 'attrByPath attrPath null pkgs' in calls[0][-1]
  assert 'attr = "hello";' in calls[0][-1]
  assert 'extract { pkgs = pkgs; pkg = pkg; attr = attr; }' in calls[0][-1]


def test_evaluate_nix_package_reports_a_missing_nix_binary(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  def fake_run(command: list[str], **kwargs: object) -> None:
    raise FileNotFoundError(command[0])

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  with pytest.raises(NixImportError, match='nix is not installed'):
    evaluate_nix_package('hello', REV, repo_root=tmp_path)


def test_evaluate_nix_package_reports_evaluation_failure(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    raise subprocess.CalledProcessError(1, command, b'', b'attribute not found')

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  with pytest.raises(NixImportError, match='nix eval failed for hello'):
    evaluate_nix_package('hello', REV, repo_root=tmp_path)


def test_evaluate_nix_package_reports_a_missing_attribute(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  # ``evaluate_nix_package`` throws this message from its generated expression
  # when the pinned Nixpkgs has no such attribute path.  The importer records
  # that terminal outcome instead of queueing the attr for triage.
  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    raise subprocess.CalledProcessError(
      1,
      command,
      b'',
      b'error: nix package not found: hello',
    )

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  with pytest.raises(
    NixUnknownAttributeError, match='hello: attribute not found in pinned Nixpkgs'
  ):
    evaluate_nix_package('hello', REV, repo_root=tmp_path)


def test_evaluate_nix_package_uses_custom_binary_and_repo_env(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  calls: list[tuple[list[str], dict[str, object]]] = []

  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    calls.append((command, kwargs))
    return subprocess.CompletedProcess(command, 0, b'{"attr": "hello"}', b'')

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  result = evaluate_nix_package(
    'hello', REV, repo_root=tmp_path, nix_bin='/opt/nix-docker'
  )
  assert result['attr'] == 'hello'
  assert calls[0][0][0] == '/opt/nix-docker'
  env = calls[0][1].get('env')
  assert isinstance(env, dict)
  assert env['SODS_REPO_ROOT'] == str(tmp_path.resolve())


def test_evaluate_nix_package_records_renamed_alias_warnings(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(
      command,
      0,
      b'{"attr": "86box"}',
      b"evaluation warning: '_86Box' has been renamed to '_86box'\n",
    )

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  result = evaluate_nix_package('_86Box', REV, repo_root=tmp_path)
  assert result['aliasOf'] == '_86box'


def test_evaluate_nix_package_ignores_unrelated_rename_warnings(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(
      command,
      0,
      b'{"attr": "hello"}',
      b"evaluation warning: 'old' has been renamed to 'new'\n",
    )

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  result = evaluate_nix_package('hello', REV, repo_root=tmp_path)
  assert 'aliasOf' not in result


def test_list_nixpkgs_packages_returns_sorted_unique_attrs(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  calls: list[list[str]] = []

  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    calls.append(command)
    return subprocess.CompletedProcess(command, 0, b'["zlib", "hello", "hello"]', b'')

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  assert list_nixpkgs_packages(REV, repo_root=tmp_path) == ['hello', 'zlib']
  assert calls and calls[0][:3] == ['nix', 'eval', '--json']
  expression = calls[0][-1]
  assert 'legacyPackages.x86_64-linux' in expression
  assert 'builtins.tryEval' in expression
  assert REV in expression


def test_list_nixpkgs_packages_rejects_invalid_output(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  def fake_run(
    command: list[str], **kwargs: object
  ) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(command, 0, b'{"not": "a list"}', b'')

  monkeypatch.setattr('sods.importers.nix.subprocess.run', fake_run)
  with pytest.raises(NixImportError, match='expected a list'):
    list_nixpkgs_packages(REV, repo_root=tmp_path)
