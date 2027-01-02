{ pkgs, pkg, attr ? "" }:
let
  # Nixpkgs rewrites ``mirror://site/path`` using its own mirror table.  Expose
  # every resolved HTTP(S) URL so the importer can use a real origin URL and
  # preserve fallbacks instead of treating the mirror URL as a source URL.
  mirrorTable = import (pkgs.path + "/pkgs/build-support/fetchurl/mirrors.nix");
  resolveMirrorUrl = url:
    let
      parts = builtins.match "mirror://([[:alpha:]]+)/(.+)" url;
    in
    if parts == null then
      [ url ]
    else
      let
        site = builtins.head parts;
        path = builtins.elemAt parts 1;
        prefixes = mirrorTable.${site} or [ ];
      in
      map (prefix: prefix + path) prefixes;
  isFetchUrl = url: builtins.match "(https?|ftp)://.*" url != null;

  # Some Nixpkgs derivations (for example androidenv's deployAndroidPackages)
  # set ``src`` to a list of fixed-output fetchurl derivations.  Select the
  # first fetchable archive so the importer can still describe a source.
  selectFetchableSource = value:
    if builtins.isList value then
      let
        candidates = builtins.filter (
          item:
          builtins.isAttrs item
          && (
            (item ? url && item.url != null)
            || (item.urls or [ ]) != [ ]
            || (item ? resolvedUrl)
            || ((item.outputHash or "") != "")
          )
        ) value;
      in
      if candidates == [ ] then null else builtins.head candidates
    else value;

  # Follow a source value through nested wrapper derivations (for example
  # certificate-ripper.src.src) until a fetchable URL/hash is found.  Local
  # paths and strings are not fetchable sources.
  #
  # ``applyPatches``-style source wrappers passthru the inner fetch's ``url``,
  # ``rev`` and ``outputHash`` for nix-update, but their own output is the
  # patched tree with a different content hash.  Real fetch derivations always
  # declare ``outputHashMode``, so a value that has its own ``src`` and an
  # ``outputHash`` without ``outputHashMode`` is a transformed source whose
  # patches SODS cannot represent.
  isTransformedSource = value:
    builtins.isAttrs value
    && (value ? src)
    && (value ? outputHash)
    && !(value ? outputHashMode);

  sourceTransformed = value: depth:
    if depth <= 0 then false
    else if builtins.isList value then
      builtins.any (item: sourceTransformed item depth) value
    else if !(builtins.isAttrs value) then false
    else if isTransformedSource value then true
    else if value ? src then sourceTransformed value.src (depth - 1)
    else false;

  # Ruby bundler environments (``bundlerApp``/``bundlerEnv``) assemble a
  # gemset: their ``buildCommand`` names every gem's fixed-output derivation,
  # and the first one is an arbitrary dependency rather than the package's own
  # source (``redis-dump`` would be imported from ``drydock-0.6.9.gem``).  They
  # have no source of their own, so report missing source metadata instead of
  # fabricating a package out of a dependency gem.
  isBundlerEnv = value:
    builtins.isAttrs value
    && (value ? gems)
    && builtins.isAttrs value.gems
    && ((value ? bundler) || (value ? gemType) || (value ? wrappedRuby));

  # Follow a source value through wrapper derivations until a fetchable
  # URL/hash is found.
  sourceLeaf = value: depth:
    if depth <= 0 then null
    else if builtins.isList value then selectFetchableSource value
    else if !(builtins.isAttrs value) then null
    else if isTransformedSource value then null
    else if (value ? url && value.url != null)
            || (value.urls or [ ]) != [ ]
            || (value ? resolvedUrl)
            || ((value.outputHash or "") != "") then value
    else if value ? src then sourceLeaf value.src (depth - 1)
    else if (value ? jar)
            && builtins.isAttrs value.jar
            && isFixedOutputFetch value.jar then
      sourceLeaf value.jar (depth - 1)
    else if value ? buildCommand then
      if isBundlerEnv value then null
      else
        let wrapped = wrapperSource value;
        in if wrapped == null then null else value // wrapped
    else null;

  # Some source wrappers are derivations that copy files out of a fixed-output
  # fetch derivation (for example LLVM's ``clang-src`` runCommand) without
  # exposing the fetch hash on the wrapper itself.  The wrapper's build command
  # string context still names the underlying fetch derivation, whose ``.drv``
  # records the fixed-output hash and mode.
  fixedOutputHashFromDrv = drvPath:
    let
      read = builtins.tryEval (builtins.readFile drvPath);
    in
    if !read.success then null
    else
      let
        text = read.value;
        parts = builtins.filter builtins.isString (builtins.split "\"" text);
        at = index: if builtins.length parts > index then builtins.elemAt parts index else "";
        modeField = at 5;
        hashHex = at 7;
      in
      if at 1 != "out" || hashHex == "" then null
      else
        let
          recursive = builtins.substring 0 1 modeField == "r";
          algo =
            if recursive
            then builtins.substring 2 (builtins.stringLength modeField - 2) modeField
            else modeField;
        in
        if algo == "" then null
        else
          let
            parsed = builtins.tryEval (builtins.convertHash {
              hash = hashHex;
              hashAlgo = algo;
              toHashFormat = "sri";
            });
          in
          if !parsed.success then null
          else {
            outputHash = parsed.value;
            outputHashAlgo = algo;
            outputHashMode = if recursive then "recursive" else "flat";
          };

  # The fixed-output derivation's JSON environment also records the original
  # upstream URLs.  The drv escapes quotes inside that JSON, so extract the
  # ``urls`` array with a targeted regex instead of decoding the whole string.
  fixedOutputUrlsFromDrv = drvPath:
    let
      read = builtins.tryEval (builtins.readFile drvPath);
    in
    if !read.success then null
    else
      let
        parts = builtins.split "urls" read.value;
      in
      if builtins.length parts < 3 then null
      else
        let
          tail = builtins.head (builtins.split "]" (builtins.elemAt parts 2));
          matches = builtins.filter builtins.isList (
            builtins.split "((https?|ftp|mirror)://[^\"\\\\]+)" tail
          );
          urls = map builtins.head matches;
        in
        if urls == [ ] then null else urls;

  # Direct input derivation paths recorded in a ``.drv`` file.  Nixpkgs turns
  # some packages (for example the bootstrap-stage ``libidn2`` override) into a
  # ``runCommandLocal`` wrapper whose build command references the real package
  # derivation while the wrapper itself carries no ``src``.
  inputDrvPaths = drvPath:
    let
      read = builtins.tryEval (builtins.readFile drvPath);
    in
    if !read.success then [ ]
    else
      let
        parts = builtins.split "\"(/nix/store/[^\\\"]+\\.drv)\"" read.value;
        matches = builtins.filter builtins.isList parts;
      in map builtins.head matches;

  # Follow a package derivation to its own fixed-output source fetch.
  fetchSourceFromDrv = drvPath:
    let
      inputs = inputDrvPaths drvPath;
      sources = builtins.filter (item: item != null) (map (
        input:
        let
          hash = fixedOutputHashFromDrv input;
          urls = fixedOutputUrlsFromDrv input;
        in
        if hash == null || urls == null then null
        else hash // { inherit urls; url = builtins.head urls; }
      ) inputs);
    in
    if sources == [ ] then null else builtins.head sources;

  # Aggregators such as ``symlinkJoin`` keep ``paths`` as store path strings
  # whose string context names the wrapped derivations.  Follow each context
  # derivation to its fixed-output source so the aggregator exposes a real
  # fetchable origin instead of reporting missing source metadata.
  storePathSource = value:
    let
      context = builtins.getContext value;
      drvPaths = builtins.filter (
        path: builtins.match ".*\\.drv$" path != null
      ) (builtins.attrNames context);
      sources = builtins.filter (item: item != null) (
        map fetchSourceFromDrv drvPaths
      );
    in
    if sources == [ ] then null else builtins.head sources;

  wrapperSource = value:
    let
      context = builtins.getContext (value.buildCommand or "");
      drvPaths = builtins.filter (
        path: builtins.match ".*\\.drv$" path != null
      ) (builtins.attrNames context);
      sources = builtins.filter (item: item != null) (map (
        drvPath:
        let
          hash = fixedOutputHashFromDrv drvPath;
          urls = fixedOutputUrlsFromDrv drvPath;
        in
        if hash == null || urls == null then null
        else hash // { inherit urls; url = builtins.head urls; }
      ) drvPaths);
      # Fall back to a wrapped package derivation with the same store name as
      # the wrapper (for example ``libidn2-2.3.8.drv`` inside the no-bootstrap
      # reference wrapper for ``libidn2``).
      name = value.name or "";
      matchesName = path:
        let
          base = stripSuffix ".drv" (builtins.baseNameOf path);
        in
        name != "" && stripSuffix "-${name}" base != base;
      wrappedSources = builtins.filter (item: item != null) (
        map fetchSourceFromDrv (builtins.filter matchesName drvPaths)
      );
    in
    if sources != [ ] then builtins.head sources
    else if wrappedSources != [ ] then builtins.head wrappedSources
    else null;

  wrapperSourceHash = value:
    let
      context = builtins.getContext (value.buildCommand or "");
      drvPaths = builtins.filter (
        path: builtins.match ".*\\.drv$" path != null
      ) (builtins.attrNames context);
      hashes = builtins.filter (item: item != null) (map fixedOutputHashFromDrv drvPaths);
    in
    if hashes == [ ] then null else builtins.head hashes;

  # A source is directly fetchable when it exposes a URL or hash.  Wrapper
  # derivations (for example resholve's ``unresholved`` build) point ``src`` at
  # an intermediate derivation whose own ``src`` is the fetchable origin.
  hasFetchableSource = value:
    (value.src or null) != null
    && (
      ((value.src ? url) && value.src.url != null)
      || (value.src.urls or [ ]) != [ ]
      || (value.src ? resolvedUrl)
      || ((value.src.outputHash or "") != "")
    );

  # ``wrapCC``/``wrapCCWith`` derivations (for example ``gccgo``,
  # ``gfortran`` or ``clang``) are wrapper scripts around a compiler
  # derivation carried in ``cc``.  The wrapper has no source of its own; the
  # real compiler build lives in ``cc``.
  isCompilerWrapper = value:
    builtins.isAttrs value
    && (value ? cc)
    && (value ? targetPrefix)
    && (value ? bintools);

  # Wrapper derivations (for example ``telegram-desktop.override``) carry the
  # metadata and outputs but leave ``src`` on their inner build.  Follow
  # wrapper and aggregated environment structures recursively, with a depth
  # bound so a malformed wrapper chain cannot recurse forever.
  packageWithSourceDepth = depth: value:
    if depth <= 0 then value
    else if hasFetchableSource value then value
    else if isCompilerWrapper value && builtins.isAttrs value.cc then
      let
        resolved = packageWithSourceDepth (depth - 1) value.cc;
      in
      if hasFetchableSource resolved then resolved else value
    else if value ? unwrapped then packageWithSourceDepth (depth - 1) value.unwrapped
    else if value ? unresholved then packageWithSourceDepth (depth - 1) value.unresholved
    # Plugin aggregators (for example nixops_unstable_full) expose a
    # ``lib.lazyDerivation`` wrapper that keeps only generic derivation
    # attributes and hides the real build recipe in ``internals.rawPackage``.
    else if (value ? internals)
            && builtins.isAttrs value.internals
            && (value.internals ? rawPackage)
            && builtins.isAttrs value.internals.rawPackage
    then packageWithSourceDepth (depth - 1) value.internals.rawPackage
    else if value ? originalSrc then value // { src = value.originalSrc; }
    else if (value ? paths) && builtins.isList value.paths
            && !(isBundlerEnv value)
    then
      let
        sourceOf = item:
          if builtins.isAttrs item then
            let resolved = packageWithSourceDepth (depth - 1) item;
            in if hasFetchableSource resolved then resolved.src else null
          else if builtins.isString item then storePathSource item
          else null;
        found = builtins.filter (item: item != null) (map sourceOf value.paths);
      in
      if found == [ ] then value
      else value // { src = builtins.head found; }
    else value;
  packageWithSource = value: packageWithSourceDepth 4 value;

  stripSuffix = suffix: value:
    let
      valueLength = builtins.stringLength value;
      suffixLength = builtins.stringLength suffix;
    in
    if valueLength > suffixLength
       && builtins.substring (valueLength - suffixLength) suffixLength value == suffix
    then builtins.substring 0 (valueLength - suffixLength) value
    else value;

  siblingCandidates = attr: pname:
    let
      pnameBase = stripSuffix "-wrapper" pname;
      names = [
        "${attr}-unwrapped"
        "${pname}-unwrapped"
        "${pnameBase}-unwrapped"
        (stripSuffix "-all-wrapped" attr)
        (stripSuffix "-wrapped" attr)
        (stripSuffix "-with-plugins" attr)
        (stripSuffix "-with-packages" attr)
        (stripSuffix "-with-extensions" attr)
        (stripSuffix "-full" attr)
        (stripSuffix "-with-plugins" pname)
        (stripSuffix "-with-packages" pname)
        (stripSuffix "-with-extensions" pname)
        (stripSuffix "-full" pname)
        pname
        pnameBase
      ];
    in builtins.filter (name: name != "") names;

  # Thin top-level wrappers (for example a ``runCommand`` that links binaries
  # out of ``python3.withPackages``) carry metadata but no source; the real
  # package lives in a language package set such as ``python3Packages``.
  siblingPackageSets = [ pkgs.python3Packages ];

  loadSibling = set: name:
    if !(builtins.hasAttr name set) then null
    else
      let result = builtins.tryEval (packageWithSource set.${name});
      in if result.success && hasFetchableSource result.value
         then result.value else null;

  siblingPackage = attr: value:
    let
      pname = value.pname or value.name or "";
      names = siblingCandidates attr pname;
      loadTop = name:
        if name == attr then null else loadSibling pkgs name;
      loadSet = name:
        let found = builtins.filter (item: item != null) (
          map (set: loadSibling set name) siblingPackageSets
        );
        in if found == [ ] then null else builtins.head found;
      foundTop = builtins.filter (item: item != null) (map loadTop names);
      foundSet = builtins.filter (item: item != null) (map loadSet names);
      found = if foundTop != [ ] then foundTop else foundSet;
    in
    if attr == "" || hasFetchableSource value then null
    else if found == [ ] then null
    else builtins.head found;

  # Dependency traversal reaches packages through spliced package scopes (for
  # example Qt6 modules propagated from one module to another).  Those copies
  # are rebuilt as plain derivations whose ``meta`` keeps only the generic
  # mkDerivation fields and loses homepage, description, license and
  # platforms.  The canonical package set still exposes the same derivation
  # path with complete metadata, so recover it instead of reporting an empty
  # license that excludes the whole closure from the public store.
  completeMetaSets = builtins.filter builtins.isAttrs [
    pkgs
    (pkgs.qt6 or null)
    (pkgs.kdePackages or null)
    (pkgs.libsForQt5 or null)
    pkgs.python3Packages
    (pkgs.python312Packages or null)
    (pkgs.python313Packages or null)
    (pkgs.python314Packages or null)
  ];

  safeEval =
    expression:
    let
      result = builtins.tryEval expression;
    in
    if result.success then result.value else null;

  completeMeta =
    value:
    let
      raw = value.meta or { };
      stripped =
        !(raw ? license) && !(raw ? description) && !(raw ? homepage);
      pname = safeEval (value.pname or "");
      drvPath = safeEval (builtins.unsafeDiscardStringContext (value.drvPath or ""));
      load =
        set:
        safeEval (
          if builtins.isString pname && pname != "" && builtins.hasAttr pname set
          then set.${pname}
          else null
        );
      keepsLicense =
        candidate:
        builtins.isAttrs candidate
        && safeEval (
          candidate ? meta && ((candidate.meta or { }) ? license)
        ) == true
        && safeEval ((candidate.meta.license or "") != "") == true;
      sameDerivation =
        candidate:
        safeEval (
          builtins.unsafeDiscardStringContext (candidate.drvPath or "") == drvPath
        ) == true;
      matches = builtins.filter
        (candidate: keepsLicense candidate && sameDerivation candidate)
        (map load completeMetaSets);
    in
    if stripped && matches != [ ] then (builtins.head matches).meta else raw;

  # A fixed-output ``fetchurl`` derivation (for example all-cabal-hashes) is
  # itself the package: its URL and hash live on the derivation instead of a
  # ``src`` attribute.
  isFixedOutputFetch = value:
    ((value.outputHash or "") != "")
    && (
      (value ? url && value.url != null)
      || (value.urls or [ ]) != [ ]
      || (value ? resolvedUrl)
    );

  metadataFor = attr: package:
    let
      compilerPackage =
        if isCompilerWrapper package
           && !(hasFetchableSource package)
           && builtins.isAttrs package.cc
        then
          let
            resolved = packageWithSourceDepth 3 package.cc;
          in
          if hasFetchableSource resolved then resolved else null
        else null;
    in
    if compilerPackage != null
    then metadataFor attr compilerPackage
    else
    let
      direct = packageWithSource package;
      sibling = siblingPackage attr direct;
      # A script wrapper with no build inputs carries none of the wrapper's
      # build metadata: use the sibling package that owns the source instead.
      wrapperSibling =
        sibling != null
        && (direct ? buildCommand)
        && (direct.nativeBuildInputs or [ ]) == [ ]
        && (direct.buildInputs or [ ]) == [ ];
      effective =
        if hasFetchableSource direct then direct
        else if sibling == null then direct
        else if wrapperSibling then sibling
        else direct // { src = sibling.src; };
      nativeInputs = effective.nativeBuildInputs or [ ];
      inputNames = map (x: x.pname or x.name or "") nativeInputs;
      hasInput = name: builtins.elem name inputNames;
      # Modern Nixpkgs Python builders pass build backends through the
      # ``build-system`` attribute instead of listing them in
      # nativeBuildInputs.
      buildSystemInputs =
        if builtins.isList (effective.build-system or null)
        then effective.build-system
        else [ ];
      buildSystemNames = map (x: x.pname or x.name or "") buildSystemInputs;
      # Recipes may explicitly set ``pyproject = null``; treat only a true
      # boolean as opting into the pyproject build path.
      hasPyproject = (effective.pyproject or false) == true;
      # Font recipes without the ``installFonts`` setup hook install their
      # files directly from a custom ``installPhase`` (for example
      # ``install -D -t $out/share/fonts/truetype $src/*.ttf``).  Treat that
      # phase as the font build system instead of falling through to the
      # autotools default, which would try to run ``make``.
      fontInstallPhase =
        builtins.isString (effective.installPhase or "")
        && builtins.length (
             builtins.split "share/fonts" (effective.installPhase or "")
           )
           > 1;
      # Upstream build flags (``configureFlags`` for autotools, ``cmakeFlags``
      # for CMake, ``mesonFlags`` for Meson) carry required feature and path
      # settings.  Carry static flags verbatim; flags that reference Nix store
      # paths or placeholders cannot be mapped to SODS inputs and are dropped.
      # ``builtins.placeholder`` values carry no string context, so test for
      # their content as well as for derivation context.
      placeholders = map builtins.placeholder (
        [
          "out"
          "dev"
          "bin"
          "man"
          "doc"
          "info"
          "lib"
          "debug"
          "devdoc"
          "static"
          "getent"
          "libgcc"
          "checksum"
        ]
        ++ (effective.outputs or [ ])
      );
      hasPlaceholder = item:
        builtins.any (
          placeholder: builtins.match ".*${placeholder}.*" item != null
        ) placeholders;
      staticFlags = name:
        let
          raw = effective.${name} or [ ];
          items =
            if builtins.isList raw then raw
            else if builtins.isString raw then [ raw ]
            else [ ];
          normalize = item:
            builtins.replaceStrings
              [ (builtins.placeholder "out") ]
              [ "@OUT@" ]
              item;
        in
        builtins.filter (item: !(hasPlaceholder item)) (
          builtins.map normalize (
            builtins.filter (
              item: builtins.isString item && builtins.getContext item == { }
            ) items
          )
        );
      configureFlags = staticFlags "configureFlags";
      cmakeFlags = staticFlags "cmakeFlags";
      mesonFlags = staticFlags "mesonFlags";
      makeFlags = staticFlags "makeFlags";
      installFlags = staticFlags "installFlags";
      # The Nixpkgs cmake hook creates ``cmakeBuildDir`` (default ``build``)
      # inside the source tree, enters it and runs ``cmake $cmakeDir`` with
      # ``cmakeDir`` defaulting to ``..``.  A recipe that points ``cmakeDir``
      # at a subdirectory keeps its CMakeLists.txt below the source root, so
      # carry the static values into the metadata for the importer.
      staticString = name:
        let
          raw = effective.${name} or "";
        in
        if builtins.isString raw && builtins.getContext raw == { } then raw else "";
      cmakeDir = staticString "cmakeDir";
      cmakeBuildDir = staticString "cmakeBuildDir";
      dontUseCmakeBuildDir = effective.dontUseCmakeBuildDir or false;
      # OpenSSL-style recipes ship a perl ``Configure`` script (capital C)
      # instead of an autotools ``configure``; they need a build system that
      # passes the host target and installs with ``make install_sw``.  The
      # script may be a plain string or a per-system attribute set.
      configureScript =
        let
          raw = effective.configureScript or "";
          system = pkgs.stdenv.hostPlatform.system;
        in
        if builtins.isString raw then
          raw
        else if builtins.isAttrs raw then
          raw.${system} or ""
        else
          "";
      # ``fetchMavenArtifact`` wrappers install a prebuilt jar from a
      # fixed-output ``fetchurl`` exposed as the ``jar`` passthru attribute,
      # without setting ``src`` on the wrapper derivation.
      srcJarSource =
        if (effective ? src)
           && builtins.isAttrs effective.src
           && (effective.src ? jar)
           && builtins.isAttrs effective.src.jar
           && isFixedOutputFetch effective.src.jar
        then effective.src.jar
        else null;
      jarSource =
        if (effective ? jar)
           && builtins.isAttrs effective.jar
           && isFixedOutputFetch effective.jar
        then effective.jar
        else srcJarSource;
      jarWrapperUnpacks =
        (effective.dontUnpack or false)
        || (
          builtins.isAttrs (effective.src or null)
          && (effective.src.dontUnpack or false)
        );
      isJarPackage = jarSource != null && jarWrapperUnpacks;
      # Some derivations (for example stdenv builds using ``srcs``) provide a
      # list of sources instead of a single ``src``.  Select the first
      # fetchable source so it can still be described as an origin.
      rawSrc =
        if (effective ? src) && effective.src != null
        then effective.src
        else if effective ? srcs then effective.srcs
        else if jarSource != null then jarSource
        else if effective ? buildCommand then effective
        else null;
      src = sourceLeaf rawSrc 4;
      meta = completeMeta package;
      isFetchOnly = src == null && isFixedOutputFetch effective;
      fetchSource = if src != null then src else if isFetchOnly then effective else null;
      wrapperHash =
        if fetchSource == null || ((fetchSource.outputHash or "") != "")
        then null
        else wrapperSourceHash fetchSource;
      sourceMetadata =
        if fetchSource == null then null
        else fetchSource // (if wrapperHash == null then { } else wrapperHash);
      # Source lists (``srcs = [ ./a.rules ./b.rules ]``) are local when any
      # entry is an in-tree file, so the importer reports the source as
      # unavailable instead of queueing it as missing metadata.
      localSource = value:
        builtins.isString value
        || builtins.isPath value
        || (builtins.isList value && builtins.any localSource value);
      # Wrapper recipes (for example ``writeShellApplication`` or
      # ``installPhase`` copying in-tree scripts, udev rules or docs) embed
      # Nixpkgs files directly instead of unpacking a fetched ``src``.  Nix
      # records those copied files in the string context with ``path = true``,
      # so their presence in a build phase means the recipe's only source is a
      # local file that cannot be fetched upstream.
      localPathInString = value:
        builtins.isString value
        && (
          let
            context = builtins.getContext value;
          in builtins.any (
            path: context.${path}.path or false
          ) (builtins.attrNames context)
        );
      recipePhaseFields = [
        "buildCommand"
        "buildPhase"
        "installPhase"
        "preInstall"
        "postInstall"
        "text"
      ];
      localRecipeSource = builtins.any (
        name:
        let
          result = builtins.tryEval (localPathInString (effective.${name} or null));
        in result.success && result.value
      ) recipePhaseFields;
      sourceReason =
        if fetchSource != null then null
        else if rawSrc != null && sourceTransformed rawSrc 4 then "patched"
        else if rawSrc != null && localSource rawSrc then "local"
        else if localRecipeSource then "local"
        else "missing";
      # Multi-project repositories (for example pypa/setuptools-scm, whose
      # ``vcs-versioning`` subdirectory carries its own pyproject.toml, or
      # pypa/flit with ``postPatch = "cd flit_core"``) select the project
      # directory with a ``postPatch`` that only changes into a
      # subdirectory.  Treat that as the source root so the importer builds
      # the intended project instead of the repository root.
      postPatchSourceRoot =
        let
          postPatch = effective.postPatch or null;
          match =
            if builtins.isString postPatch
            then builtins.match
              "[[:space:]]*(pushd[[:space:]]+|cd[[:space:]]+)(\"[^\"]+\"|[^[:space:];]+)[[:space:]]*;?[[:space:]]*"
              postPatch
            else null;
          dir = if match == null then "" else builtins.elemAt match 1;
        in
        if dir == "" then ""
        else builtins.replaceStrings [ "\"" ] [ "" ] dir;
      # Some recipes select a subdirectory in ``postUnpack`` instead of the
      # ``sourceRoot`` attribute (for example icu4c's
      # ``sourceRoot=''${sourceRoot}/source`` or Haskell subset builds using
      # ``sourceRoot+=/subdir``).  Parse those shell assignments so the
      # unpacked source enters the same directory.
      postUnpackSourceRoot =
        let
          postUnpack = effective.postUnpack or null;
          text = if builtins.isString postUnpack then postUnpack else "";
          patterns = [
            "sourceRoot=\"?[$][{]sourceRoot[}]/([^[:space:];\"']+)"
            "sourceRoot=\"?[$]sourceRoot/([^[:space:];\"']+)"
            "sourceRoot\\+=\"?/([^[:space:];\"']+)"
          ];
          extract = pattern:
            let
              parts = builtins.split pattern text;
            in
            if builtins.length parts > 1 then
              let captured = builtins.elemAt parts 1;
              in if builtins.isList captured && captured != [ ] then builtins.head captured else ""
            else "";
          matches = builtins.filter (value: value != "") (map extract patterns);
        in
        if matches != [ ] then builtins.head matches else "";
      declaredSourceRoot = effective.sourceRoot or "";
      sourceRootFromPostUnpack =
        !(builtins.isString declaredSourceRoot && declaredSourceRoot != "")
        && postUnpackSourceRoot != "";
      sourceRoot =
        if builtins.isString declaredSourceRoot && declaredSourceRoot != "" then declaredSourceRoot
        else if sourceRootFromPostUnpack then postUnpackSourceRoot
        else postPatchSourceRoot;
      srcUrl =
        if fetchSource == null then null
        else if fetchSource ? url then fetchSource.url
        else if (fetchSource.urls or [ ]) != [ ] then builtins.head fetchSource.urls
        else null;
      srcUrls =
        if fetchSource == null then [ ]
        else (fetchSource.urls or (if srcUrl == null then [ ] else [ srcUrl ]));
      resolvedUrls =
        if fetchSource == null then [ ]
        else
          let
            resolved = builtins.concatLists (map resolveMirrorUrl srcUrls);
            withResolvedUrl = if fetchSource ? resolvedUrl then resolved ++ [ fetchSource.resolvedUrl ] else resolved;
          in builtins.filter isFetchUrl withResolvedUrl;
      licenseValue = meta.license or "";
      # Nixpkgs describes a license as an expression tree (``licenseType``:
      # ``simple``/``compound``/``exception``/``plus``).  Compound expressions
      # (``MIT OR Apache-2.0``), exceptions (``Apache-2.0 WITH
      # LLVM-exception``) and simple licenses without an SPDX id (public
      # domain) carry no top-level ``spdxId``: reading one directly reported an
      # empty license, and the public store excludes every package whose graph
      # carries an unknown or empty license.  ``lib.licenses.toSPDX`` renders
      # the whole expression as an SPDX string; the short or full name keeps
      # legacy attrsets without an SPDX id non-empty.
      licenseName = item:
        let
          rendered =
            if builtins.isAttrs item && item ? licenseType
               && pkgs.lib ? licenses && pkgs.lib.licenses ? toSPDX
            then
              let attempt = builtins.tryEval (pkgs.lib.licenses.toSPDX item);
              in if attempt.success then attempt.value else ""
            else "";
        in
        if rendered != "" then rendered
        else if builtins.isAttrs item && item ? spdxId && item.spdxId != null then item.spdxId
        else if builtins.isAttrs item && item ? shortName && item.shortName != null then item.shortName
        else if builtins.isAttrs item && item ? fullName && item.fullName != null then item.fullName
        else "";
      licenseText = value:
        if builtins.isString value then value
        else if builtins.isList value then
          builtins.concatStringsSep " OR " (
            builtins.filter (text: text != "") (map licenseText value)
          )
        else licenseName value;
      license = if licenseValue == "" then "" else licenseText licenseValue;
      licenseFree =
        let
          itemFree = item:
            if !(builtins.isAttrs item) then null
            else if item ? licenseType && pkgs.lib ? licenses && pkgs.lib.licenses ? isFree
            then
              let attempt = builtins.tryEval (pkgs.lib.licenses.isFree item);
              in if attempt.success then attempt.value else null
            else if item ? free && builtins.isBool item.free then item.free
            else null;
          values =
            if builtins.isString licenseValue || licenseValue == "" then [ ]
            else if builtins.isList licenseValue then licenseValue
            else [ licenseValue ];
          flags = map itemFree values;
        in
        if licenseValue == "" || flags == [ ] || builtins.any (flag: flag == null) flags
        then null
        else builtins.all (flag: flag) flags;
      homepageValue = meta.homepage or "";
      homepage =
        if builtins.isList homepageValue then builtins.concatStringsSep " " homepageValue
        else homepageValue;
      formatValue = effective.format or "";
      # Nixpkgs refuses to evaluate packages that are unavailable on the
      # requested host platform, marked insecure, or unfree.  The importer
      # evaluates with relaxed policy (``handleEvalIssue``,
      # ``allowUnsupportedSystem``) so it can read the metadata and skip
      # packages that cannot build on the import host at all.
      platforms = builtins.filter builtins.isString (meta.platforms or [ ]);
      availableOnHost = pkgs.lib.meta.availableOn pkgs.stdenv.hostPlatform package;
      baseBuildSystem =
        if isFetchOnly then "fetchurl"
        else if isJarPackage then "jar"
        else if hasInput "cmake" then "cmake"
        else if (effective ? cargoDeps) then "cargo"
        else if hasInput "meson" || hasInput "ninja" then "meson"
        else if hasInput "installFonts" || hasInput "install-fonts-hook" || fontInstallPhase then "fonts"
        else if hasInput "python3" && (
          hasInput "setuptools"
          || hasInput "flit-core"
          || hasInput "hatchling"
          || hasInput "poetry-core"
          || hasInput "uv-build"
          || buildSystemNames != [ ]
          || hasPyproject
        ) then
          (if (builtins.isString formatValue && formatValue == "pyproject")
              || hasPyproject
           then "pyproject" else "setuptools")
        else if builtins.isString formatValue && formatValue == "pyproject" then "pyproject"
        else if builtins.match "\\./Configure( .*)?" configureScript != null then "openssl"
        # Perl module recipes (``buildPerlPackage``) configure with ``perl
        # Makefile.PL`` or ``perl Build.PL`` and carry an empty
        # ``configureFlags`` list, which would otherwise look like gnu.
        else if (effective ? perlModule) then "perl"
        else if (effective ? configureFlags) || hasInput "autoconf" || hasInput "automake" || hasInput "gnu-config" then "gnu"
        else "unknown";
      # Some GNU recipes (glibc) configure in a separate build directory set up
      # by ``preConfigure``: the hook creates ``build``, enters it, and points
      # configure at ``../configure``.  Such a source tree holds no in-source
      # Makefile, so the package needs the out-of-tree GNU phases.
      preConfigureText = effective.preConfigure or "";
      preConfigureContains = needle:
        builtins.isString preConfigureText
        && builtins.length (builtins.split needle preConfigureText) > 1;
      separateBuildDirectory =
        (preConfigureContains "mkdir build" || preConfigureContains "mkdir -p build")
        && (preConfigureContains "cd build" || preConfigureContains "cd ./build")
        && preConfigureContains "../configure";
      buildSystem =
        if baseBuildSystem == "gnu" && separateBuildDirectory
        then "gnu-out-of-tree"
        else baseBuildSystem;
      # A Nix stdenv (and its variants such as gccStdenv or clangStdenv) is a
      # build environment, not a package: it exposes ``mkDerivation`` and a
      # host platform instead of a source.  Classify it so the importer keeps
      # it out of triage instead of reporting an unknown build system.
      isStdenv =
        builtins.isAttrs package
        && (package ? mkDerivation)
        && (package ? hostPlatform);
      # Setup hooks built with ``makeSetupHook`` (for example
      # installShellFiles) install their script as ``nix-support/setup-hook``
      # even when their pname does not end in ``-hook``.  They are build hooks,
      # not packages, and must stay out of triage.
      isSetupHook =
        builtins.isString (package.buildCommand or null)
        && builtins.length (
             builtins.split "nix-support/setup-hook" package.buildCommand
           )
           > 1;
      packageKind =
        if isStdenv then "stdenv"
        else if isSetupHook
           || builtins.match ".*-hook$" (package.pname or "") != null
           || builtins.match ".*Hook$" (package.name or "") != null
        then "hook"
        else "package";
    in
    {
      attr = effective.pname or effective.name or "";
      name = effective.name or "";
      pname = effective.pname or "";
      version = effective.version or "";
      description = meta.description or "";
      homepage = homepage;
      license = license;
      licenseFree = licenseFree;
      buildSystem = buildSystem;
      packageKind = packageKind;
      platforms = platforms;
      availableOnHost = availableOnHost;
      doCheck = effective.doCheck or true;
      dontInstallFonts = effective.dontInstallFonts or false;
      dontInstallWebfonts = effective.dontInstallWebfonts or false;
      outputs = package.outputs or [ "out" ];
      configureFlags = configureFlags;
      cmakeFlags = cmakeFlags;
      mesonFlags = mesonFlags;
      makeFlags = makeFlags;
      installFlags = installFlags;
      cmakeDir = cmakeDir;
      cmakeBuildDir = cmakeBuildDir;
      dontUseCmakeBuildDir = dontUseCmakeBuildDir;
      sourceRoot = sourceRoot;
      sourceRootFromPostUnpack = sourceRootFromPostUnpack;
      sourceReason = sourceReason;
      source =
        if sourceMetadata == null then null
        else {
          name = sourceMetadata.name or "";
          url = srcUrl;
          urls = srcUrls;
          resolvedUrls = resolvedUrls;
          sha256 = sourceMetadata.outputHash or "";
          outputHashAlgo = sourceMetadata.outputHashAlgo or "";
          outputHashMode = sourceMetadata.outputHashMode or "flat";
          rev = sourceMetadata.rev or "";
          submodules = sourceMetadata.fetchSubmodules or false;
        };
    };

  # Explicit derivation inputs are output references: their outputs must exist
  # before this package can build.  Hooks and bootstrap helpers without a
  # fetchable source (for example ``nuke-refs``, whose ``src`` is a local path
  # without URL or hash) remain the responsibility of the toolchain bridge.
  directDependencies = package:
    let
      effective = packageWithSource package;
      drvKey = value:
        builtins.unsafeDiscardStringContext (
          value.drvPath or value.outPath or ""
        );
      propagatedOf = value:
        (value.propagatedBuildInputs or [ ])
        ++ (value.propagatedNativeBuildInputs or [ ]);
      roots =
        (effective.nativeBuildInputs or [ ])
        ++ (effective.buildInputs or [ ])
        ++ (effective.propagatedBuildInputs or [ ]);
      # Nixpkgs propagates build inputs through nix-support files at build
      # time; include the transitive propagated closure here so the SODS
      # package derives the same build environment from its direct inputs.
      expanded = builtins.genericClosure {
        startSet = builtins.filter (item: item.key != "") (
          map (value: { key = drvKey value; pkg = value; }) (
            builtins.filter builtins.isAttrs roots
          )
        );
        operator = item:
          builtins.filter (entry: entry.key != "") (
            map (value: { key = drvKey value; pkg = value; }) (
              builtins.filter builtins.isAttrs (propagatedOf item.pkg)
            )
          );
      };
      candidates = map (item: item.pkg) expanded;
      # A dependency's source is fetchable when it names a URL and a hash, or
      # when it is a runCommand wrapper around a fixed-output fetch (LLVM's
      # ``clang-src``/``llvm-src``, which copy the upstream tarball).  Resolve
      # wrapped sources exactly like ``metadataFor`` does for the root so those
      # derivations stay in the graph instead of being dropped silently.
      fetchable = value:
        let
          rawSrc = value.src or null;
          src = if builtins.isList rawSrc then selectFetchableSource rawSrc else rawSrc;
          directed =
            src != null
            && ((src ? url) || (src.urls or [ ]) != [ ])
            && ((src.outputHash or "") != "");
          wrapped = if src == null then null else sourceLeaf src 4;
          wrappedHash =
            if wrapped == null then null
            else if (wrapped.outputHash or "") != "" then wrapped.outputHash
            else wrapperSourceHash wrapped;
        in directed
        || (
          wrapped != null
          && wrappedHash != null
          && ((wrapped ? url && wrapped.url != null) || (wrapped.urls or [ ]) != [ ])
        );
      usable = value:
        builtins.isAttrs value
        && (value.type or "") == "derivation"
        && fetchable value;
      keyed = map (value: {
        key = builtins.unsafeDiscardStringContext value.drvPath;
        pkg = value;
      }) (
        builtins.filter usable candidates
      );
    in builtins.attrValues (builtins.listToAttrs (map (item: {
      name = item.key;
      value = item;
    }) keyed));

  nodeMetadata = node:
    (metadataFor "" node.pkg) // {
      drvPath = node.key;
      dependencies = map (item: item.key) (directDependencies node.pkg);
    };

  rootKey = builtins.unsafeDiscardStringContext (pkg.drvPath or "");
  closure = builtins.genericClosure {
    startSet = [ { key = rootKey; pkg = pkg; } ];
    operator = node: directDependencies node.pkg;
  };
  dependencyGraph = builtins.listToAttrs (map (node: {
    name = node.key;
    value = nodeMetadata node;
  }) closure);
  # Nixpkgs recipes for packages that cannot build on the host platform (Darwin
  # binaries, ARM firmware, EULA-gated installers) often throw while selecting
  # their ``src`` or build system.  Report the platform list and the
  # unavailability flag without forcing the recipe so the importer files the
  # attr as unsupported-platform instead of failing its nix eval.
  safeText = value:
    let result = builtins.tryEval value;
    in if result.success && builtins.isString result.value then result.value else "";
  safePlatforms = value:
    let
      meta = value.meta or { };
      result = builtins.tryEval (meta.platforms or [ ]);
    in
    if result.success && builtins.isList result.value
    then builtins.filter builtins.isString result.value
    else [ ];
  unavailableMetadata =
    let
      meta = pkg.meta or { };
      homepageValue = meta.homepage or "";
      homepage =
        if builtins.isList homepageValue then builtins.concatStringsSep " " homepageValue
        else homepageValue;
    in
    {
      attr = attr;
      name = safeText (pkg.name or "");
      pname = safeText (pkg.pname or "");
      version = safeText (pkg.version or "");
      description = safeText (meta.description or "");
      homepage = safeText homepage;
      license = "";
      licenseFree = null;
      buildSystem = "unknown";
      packageKind = "package";
      platforms = safePlatforms pkg;
      availableOnHost = false;
      doCheck = true;
      dontInstallFonts = false;
      dontInstallWebfonts = false;
      outputs = [ "out" ];
      sourceRoot = null;
      sourceReason = null;
      source = null;
      drvPath = "";
      dependencyGraph = { };
    };
in
if !(pkgs.lib.meta.availableOn pkgs.stdenv.hostPlatform pkg) then unavailableMetadata
else
(metadataFor attr pkg) // {
  drvPath = rootKey;
  dependencyGraph = dependencyGraph;
}
