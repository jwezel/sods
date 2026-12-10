# SODS — Notes and gotchas

Things learned the hard way, kept so they are not rediscovered. Organised by
topic; append rather than rewrite.

---

## Guix

- The `guix-mirror/guix` GitHub mirror is **dead** ("Out of service", broken
  December 2023). Its `README` says to use `https://codeberg.org/guix/guix`.
  Raw file access works there:
  `https://codeberg.org/guix/guix/raw/branch/master/gnu/packages/base.scm`.
- Savannah cgit (`git.savannah.gnu.org/cgit/guix.git/plain/...`) returned 502
  during this work. Codeberg was reliable.
- Pinned Guix commit used for fixtures:
  `9c91d4c7849d4436b08ac07b28ad185cbd53575c`.
- GNU hello is in `gnu/packages/base.scm`, not `hello.scm`. Version 2.12.3,
  source sha256 `183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd`.
- zlib 1.3.1 is in `gnu/packages/compression.scm`; the Guix URIs
  (`http://zlib.net/zlib-1.3.1.tar.gz` and the SourceForge mirror) currently
  404. `https://zlib.net/fossils/zlib-1.3.1.tar.gz` is the same tarball and
  matches the declared hash `08yzf8xz…`.
- sqlite 3.39.3 is in `gnu/packages/sqlite.scm`. The URI is produced by
  `(sqlite-uri version 2022)`, which transforms `3.39.3` into `3390300` and
  yields `https://sqlite.org/2022/sqlite-autoconf-3390300.tar.gz`. The declared
  hash `1f922kq1…` matches.
- `python-attrs` 26.1.0 uses `git-fetch`. Its hash is a recursive NAR hash of
  the checkout without `.git`: `17gagrqb…`, NAR size `2051624`. Cloning the
  26.1.0 tag, removing `.git`, and NAR-hashing the tree reproduces both.
- Guix fetches sources client-side from fixed-output derivations, so a build
  farm's substitute cache may not publish the source store path. A 404 from
  bordeaux for a source path is not evidence that the path is wrong.
- `tools/guix_snapshot.py --check` re-fetches the pinned `define-public` forms
  from Codeberg and verifies all four `.scm` fixtures.

## Nix store paths

- `base32.decode` must validate the encoded **length** before indexing:
  `byte_length = len * 5 // 8` is a floor, so strings of length 1, 3, 6, ...
  used to write past the bytearray and raise `IndexError`. The check is
  `len(text) == encoded_length(byte_length)`; `decode_exact` already did this,
  but `decode` is public.
- Store directories are validated segment-wise. A single regex accepted
  `/sods/../store`, `//store`, and `/`; all three are now rejected. The store
  directory is hashed and is the deletion root, so normalization matters.
- `Hash` normalizes its algorithm to `HashAlgorithm` in `__post_init__`. A raw
  string used to pass the length check but later fail at
  `canon.py`'s `value.algorithm.value`. `Hash.parse` now raises `SodsError`
  for unknown algorithms instead of a bare `ValueError`.
- The derivation hash is computed over a **hash form**, not over the `.drv`
  text: input-addressed output paths are masked (empty string) and each input
  derivation is replaced by its own hash instead of its `.drv` store path. The
  replacement entries are sorted by **hash key**, then by requested output
  names; sorting by the original `.drv` path is wrong because two inputs can
  swap order when the store directory changes. Outputs are sorted by name in
  `Derivation.__post_init__`, so `(out, bin)` and `(bin, out)` are the same
  value.
- The hash is independent of the **input `.drv` paths**, not of the store
  directory in general. `input_srcs`, fixed output paths, and any store path
  inside the builder, arguments, or environment remain store-dir sensitive, as
  they are in Nix. The M2 test for this was single-input and did not catch the
  input-order bug above.
- `allowed_references` must be an input source or a requested input output, and
  is included in the `.drv` path's references. Otherwise the `.drv` text could
  mention a path that GC collects.
- Fixed-output derivations include their content-addressed output path in the
  hash; input-addressed derivations mask theirs. Policy fields (`substitutable`,
  `timeout`, `cores`, `local-build`, `sandbox`) are excluded from the hash but
  included in the full `.drv` form, so changing them changes the `.drv` path,
  not the output paths.
- The `.drv` full form loses `Text` context on read: strings are stored without
  the context set, exactly as in Nix. The context is recoverable from
  `inputDrvs`/`inputSrcs`, not from the strings. Canonical serialisation ignores
  context anyway, so re-serialising a read derivation yields the same bytes.
- Self-references are rejected in `DerivationGraph.add` for `Text` mentions of
  the derivation's own outputs. At the store level, input-addressed build
  outputs may self-reference because their path is derived from the derivation
  hash; copied sources and fixed outputs still reject self-references.
- The NAR format uses an **8-byte little-endian length**, not an ASCII length
  followed by a newline. The first bytes of a NAR are
  `0d 00 00 00 00 00 00 00` then `nix-archive-1` then three zero padding bytes.
  An early implementation used ASCII lengths and was wrong; the real archive
  from `cache.nixos.org` settled it.
- NAR layout: `str = uint64-le length + data + zero-padding-to-8`; the archive is
  `str("nix-archive-1")` followed by a node. Regular files have an optional
  `executable` marker (an empty string) before `contents`. Directory entries are
  sorted by raw name bytes. Symlinks store their target as a string.
- Validation was done by downloading the zstd-compressed NAR from
  `https://cache.nixos.org/nar/<narhash>.nar.zst`, decompressing it with
  Python 3.15's `compression.zstd`, and comparing bytes with `dump_path`. The
  result is byte-identical, with `NarSize 1189320` and
  `NarHash sha256:0fsxp2bg…`.
- `NarHash` is the SHA-256 of the uncompressed NAR, not of the compressed file.
  `FileHash` in the narinfo is the hash of the compressed file.
- The recipe is `sha256(type + ":" + "sha256:<hex>" + ":" + store_dir + ":" +
  name)`, then XOR-fold to 20 bytes, then base32. The **inner hash must include
  the `sha256:` prefix** when passed to `makeStorePath`. Missing that prefix was
  the first bug in the prototype.
- The outer hash-part is 20 bytes, not a 32-byte SHA-256 digest. `Hash` keeps
  full-digest invariants; `compress()` returns raw bytes.
- Flat fixed-output type string: `fixed:out:sha256:<file-hex>:`. Recursive:
  `fixed:out:r:sha256:<nar-hex>:`. Recursive SHA-256 gets type `source` instead.
- `sods hash` on the real GNU hello 2.12.3 tarball prints
  `183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd`, exactly the hash
  declared in Guix's `gnu/packages/base.scm`.
- Validated against a live cache: GNU hello 2.12.3 with store dir `/nix/store`
  is `/nix/store/wj7phsmi7ncidl8k00p489krqss7n9sd-hello-2.12.3.tar.gz`. The
  narinfo is committed at
  `tests/fixtures/nix/hello-2.12.3.tar.gz.narinfo`. With `/sods/store` the same
  input gives `mdlzlj7jrx46s46a2n99lw9rncw68hz5-hello-2.12.3.tar.gz`.
- `cache.nixos.org` serves `.narinfo` at
  `https://cache.nixos.org/<32-char-hash>.narinfo`; it does **not** necessarily
  serve `.drv` files. Do not assume derivation downloads work.
- `CA:` in a narinfo carries the original content hash in Nix base32, e.g.
  `fixed:sha256:183a6rx…`, not the inner `fixed:out:` hash.

## Build engine and bubblewrap

- `bwrap --ro-bind / /` makes the root read-only, so it **cannot create new
  mount points**. Every bind destination must already exist. Create output
  placeholder directories under the store, and bind the host build directory
  over an existing directory such as `/mnt`.
- The host bridge does **not** bind `/` anymore. It binds `/usr` and `/etc` and
  creates `/bin`, `/sbin`, `/lib`, `/lib64` symlinks into `/usr`, so `/home`,
  `/root`, `/var`, and the host `/tmp` are invisible. Store parent directories
  are created with `--dir`, which works because the sandbox root is a writable
  tmpfs when `/` is not bound.
- **The sandbox build directory must be deterministic.** GCC embeds the
  compilation directory in DWARF; a random host build directory made GNU
  hello's binary differ between two builds and broke `--check`. Binding the
  host temp directory at `/mnt` and setting `HOME`/`TMPDIR`/`PWD`/
  `NIX_BUILD_TOP` to `/mnt` fixed it.
- Outputs are staged in `<store>/.sods-output-<uuid>/<name>` and bound over
  final placeholder directories. After a successful build, remove the
  placeholder, rename the staging directory into place, then register.
- Use `--clearenv` plus `--setenv` for the sandbox environment, and pass
  `env={}` to the bubblewrap process itself.
- The host bridge requires `impure_host_toolchain=True` and
  `substitutable=False`; the engine rejects the combination with a substitutable
  derivation. It exposes the host root read-only, so it is explicitly not
  hermetic.
- Input-addressed build outputs may self-reference: GNU hello embeds `$out` in
  its info file. `register_paths(allow_self_references=True)` records a self
  edge. Copied sources and fixed outputs still reject self-references.
- The engine writes every `.drv` after its inputs are built. Without that,
  `PathInfo.deriver` points at a path that is not in the store; `verify` now
  checks the deriver as well.
- Output references must be in the declared set (input sources, requested input
  outputs, own outputs). Scanning against all valid paths alone let a build
  copy an undeclared store object and register it; that is now rejected.
- `register_paths` inserts every `ValidPaths` row before inserting `Refs`, so
  sibling-output references in multi-output derivations work.
- A full GNU hello build and `--check` pass; see
  `tests/network/test_build_hello.py`.
- `NullSandbox` refuses to build rather than silently running unsandboxed.

## Daemon and system

- The daemon is a **multi-user** Unix socket server. The socket directory is
  `0700`; with `--socket-group` a *new* directory is `0750` and group-owned, and
  the socket is `0660`. An existing non-traversable directory is refused.
  `SO_PEERCRED` plus `SO_PEERGROUPS` identifies each peer. The default policy
  allows the daemon's own UID; `--allow-uid`, `--allow-group`, and
  `--no-same-user` adjust access, and `--admin-uid`/`--admin-group` control GC.
  A denied peer gets `permission denied`. This is Linux-only.
- The daemon runs builds. A client registers the whole derivation graph with
  `write_derivation_graph`, then calls `DaemonStore.build`; the server reloads
  the graph from its store and runs `BuildEngine` there. `install`, `upgrade`,
  `system build`, and `build --daemon` use this path, so clients never build
  into a shared store themselves.
- `--build-user NAME:UID:GID` (repeatable, round-robin) runs builds as an
  unprivileged user; it requires a root daemon. The engine chowns the build and
  staging trees to that user and recursively `lchown`s the output tree back
  (without following symlinks). Without it, an unprivileged daemon builds in
  the sandbox as itself.
- The daemon sets `umask 022`; store paths are world-readable, clients read the
  store directly, and writes go through the socket. The SQLite database is
  created `0600` and stays private to the daemon.
- `add_path_to_store` over the daemon streams a NAR or flat bytes; the daemon
  never reads a client-named path, which closes the root-file-read hole.
  Uploads are bounded by `--max-upload-bytes` (default 256 MiB).
  `sods substitute --daemon` is rejected until restoration has a daemon-side
  trust model, and `register_paths` is rejected because builds run in the
  daemon.
- The protocol is one JSON request and one response per connection, handled in
  one worker thread per connection with a connection cap. `LockedStore`
  serialises each store operation, so queries run between a build's store
  calls; a build lock serialises builds and excludes GC. The daemon CLI opens
  SQLite with `cross_thread=True` because workers share the connection.
- Each connection has a read timeout, so a partial request cannot stall the
  accept loop. Requests must be JSON objects; malformed bodies and unexpected
  operation errors become error responses instead of killing the thread.
- `bind()` is separate from `serve_forever()`; `sods daemon` announces the
  socket only after binding succeeds and reports bind failures as `sods:`.
- Binding probes an existing socket: a live daemon is refused, a dead socket is
  removed, and a non-socket path or symlink is left alone. `shutdown` only
  unlinks the socket inode it created.
- `DaemonStore` implements the full `Store` protocol, including `build`;
  `register_paths` is rejected by the server. Paths are assumed to be on the
  same host; remote builders need a NAR transport.
- `Store.export_nar`/`import_nar` preserve a store path (input-addressed
  outputs) unlike `add_nar_to_store`, which derives a source path. The daemon
  sends an export as a JSON header plus raw NAR bytes and accepts imports as
  streamed uploads. `sods copy --from-socket` copies the reference closure,
  dependencies first, and requires the source and target store dirs to match.
- `sods builder --stdio` serves the same protocol over stdin/stdout;
  `CommandStore` drives a child process such as `ssh host sods builder --stdio`.
  `sods build --builder-command` and `sods copy --from-command` use it for a
  remote build followed by a local copy. TCP/TLS is not implemented.
- Client calls use a short `timeout` for queries, a longer
  `operation_timeout` for path addition, verification, GC, and the full path
  listing, and `build_timeout` for builds. Malformed responses are wrapped as
  `DaemonError` rather than leaking `KeyError`/`ValueError`.
- `sods build`, `sods store`, the package-manager commands, and `sods system
  build` accept `--daemon` (default socket) or `--daemon-socket SOCKET`;
  `open_store` then returns a `DaemonStore`. `--db` is rejected and an explicit
  `--store-dir` must match the daemon's store. Profile and state paths remain
  local, and `list-generations`/`roll-back` need no daemon.
- `OperatingSystem` is a value; `system_store_path` writes the `/etc` config,
  package manifest, and service JSON into a store object. It is a configuration
  tree, not a bootable image.
- `system_store_path` refuses a manifest whose package name/version set does not
  cover `OperatingSystem.packages`.
- `sods system build` writes `gcroots/system-<hostname>` atomically, so the
  system object survives `sods gc` and a rebuild replaces the previous root.
- `sods system build CONFIG.py` evaluates the config with `runpy`; the config is
  user code, so this is an explicit, privileged evaluation edge. Exception
  types other than `OSError`/`SodsError`/`ValueError` are wrapped as a config
  evaluation error instead of escaping as a traceback.

## Profiles and substitutes

- A profile generation is a **store object**, not a mutable directory: a
  `manifest.json` plus a symlink farm over package outputs. `add_path_to_store`
  scans symlink targets and the manifest, so the generation path references its
  packages and can be NAR-hashed.
- Generation links hold absolute store paths; the profile symlink holds the
  relative generation-link name. Switching writes a temporary symlink and
  `os.replace`s it, so readers see either the old or the new generation.
  `generations()` infers each store directory from its absolute target, so
  `list-generations`/`roll-back` work without a store or daemon. Adding a
  generation from another store is rejected, and a corrupt link raises a
  `ProfileError` naming the link.
- Every generation link is a GC root. `remove` creates a new generation without
  rebuilding; old generations keep their packages until links are deleted.
  `sods gc` uses profile generations, `gcroots/`, and a `result` symlink.
- The profile symlink farm merges top-level directories (`bin`, `share`, `lib`,
  …) with first-package-wins collisions. A file symlink shadows a later
  directory; a non-directory that cannot be merged raises `ProfileError` rather
  than `FileExistsError`. The profile manifest is the source of truth; reading
  a profile whose output vanished fails during generation creation.
- Ed25519 is implemented in pure Python; the RFC 8032 vector passes. Non-canonical
  point encodings (`y >= p` or the identity with the sign bit set) are rejected.
  It is not constant-time and protects cache metadata, not local secrets.
- Narinfo has both `FileHash` (compressed file) and `NarHash` (uncompressed
  NAR). The fingerprint is
  `1;<store-path>;<nar-hash>;<nar-size>;<comma-separated-refs>`. Signature
  failures must not be swallowed by the multi-cache fallback.
- `LocalBinaryCache` writes uncompressed NARs and signed narinfo files. The
  substitute tests remove the seed store directory and reopen the same store
  path with a fresh database; a binary cache is tied to its store directory.
- `sods install hello` produces a profile with `bin/hello`; `upgrade` creates a
  new generation, `roll-back` returns to the previous one, and `gc` keeps all
  generation roots.
- `ProfileManager.gc_roots` uses `self.state_dir / 'gcroots'`, not the process
  default state. A `--state-dir` test covers this.
- `sods gc --all` removes all generation links and the profile symlink before
  collecting, so it cannot leave a profile pointing at deleted paths.
- `delete-generations` removes explicit generation numbers or all but the
  current plus the N most recent with `--keep N`; it refuses to delete the
  current generation and leaves the store objects to GC.
- `sods shell` runs the current profile's shell (or `--command CMD`) with the
  generation's `bin`/`share`/`lib` prepended to the host search paths; it does
  not hide the host toolchain. `sods repl` starts a Python REPL with `sods`
  and `PACKAGES` in scope, or runs `--command CODE`.
- Substitutes require a trusted public key by default. `Substituter` refuses an
  unsigned narinfo unless `allow_unsigned=True`; the CLI exposes
  `--allow-unsigned` for local caches. References are fetched recursively; a
  cycle is rejected, and signature failures are never swallowed.
- `sods cache keygen` writes a `0600` hex seed and a `name:base64` public key;
  `sods cache add` publishes signed narinfos/NARs, or unsigned with no `--key`.
  The public key string is what `--public-key` expects.
- `install`/`upgrade` accept `--substitute-url`/`--substitute-urls`, keys, and
  `--allow-unsigned`; missing outputs are substituted before building, and a
  signature failure aborts while a missing substitute falls back to a build.
  Substitution with `--daemon` is rejected.

## Bootstrap seed

- `sods bootstrap` manages one hundred thirteen artifacts: `hex0-exit42`, `hex1-stage1`,
  `hex1-assembler`, `hex2-assembler`, `hex2-stage2`, `hex3-assembler`,
  `hex3-stage3`, `hex4-assembler`, `hex4-stage4`, `hex5-assembler`,
  `hex5-stage5`, `hex6-assembler`, `hex6-stage6`, `hex7-assembler`,
  `hex7-stage7`, `hex8-assembler`, `hex8-stage8`, `hex9-assembler`,
  `hex9-stage9`, `hex10-assembler`, `hex10-stage10`, `hex11-assembler`,
  `hex11-linker`, `hex11-stage11`, `hex12-compiler`, `hex12-stage12`,
  `hex13-compiler`, `hex13-stage13`, `hex14-compiler`, `hex14-stage14`,
  `hex15-compiler`, `hex15-stage15`, `hex16-compiler`, `hex16-stage16`,
  `hex17-compiler`, `hex17-stage17`, `hex18-compiler`, `hex18-stage18`,
  `hex19-compiler`, `hex19-stage19`, `hex20-compiler`, `hex20-stage20`,
  `hex21-compiler`, `hex21-stage21`, `hex22-compiler`, `hex22-stage22`,
  `hex23-compiler`, `hex23-stage23`, `hex24-compiler`, `hex24-stage24`,
  `hex25-compiler`, `hex25-stage25`, `hex26-compiler`, `hex26-stage26`,
  `hex27-compiler`, `hex27-tokenizer`, `hex28-compiler`, `hex28-parser`,
  `hex29-compiler`, `hex29-codegen`, `hex30-compiler`, `hex30-codegen`,
  `hex31-codegen`, `hex32-codegen`, `hex33-codegen`, `hex34-compiler`,
  `hex34-codegen`, `hex35-codegen`, `hex36-codegen`, `hex37-codegen`,
  `hex38-codegen`, `hex38-assembler`, `hex39-codegen`, `hex39-driver`, `hex40-compiler`, `hex40-codegen`, `hex40-driver`, `hex41-compiler`, `hex41-codegen`, `hex41-driver`, `hex42-compiler`, `hex42-codegen`, `hex42-driver`, `hex43-compiler`, `hex43-codegen`, `hex43-driver`, `hex44-compiler`, `hex44-codegen`, `hex44-driver`, `hex45-compiler`, `hex45-codegen`, `hex45-driver`, `hex46-compiler`, `hex46-codegen`, `hex46-driver`, `hex47-compiler`, `hex47-codegen`, `hex47-driver`, `hex48-compiler`, `hex48-codegen`, `hex48-driver`, `hex49-compiler`, `hex49-codegen`, `hex49-driver`, `hex50-compiler`, `hex50-codegen`, `hex50-driver`, `hex51-compiler`, `hex51-codegen`, `hex51-driver`, `hex52-compiler`,
  `hex52-codegen`, and `hex52-driver`.
- Assemblers/compilers are freestanding static x86-64 binaries: hex1 embedded
  as hex0, hex2 as hex1, hex3 as hex2, hex4 as hex3, hex5 as hex4, hex6 as
  hex5, hex7 as hex6, hex8 as hex7, hex9 as hex8, hex10 as hex9, hex11 as
  hex10, hex12–23 compilers as hex11. The seed rebuilds each from the previous
  stage without gcc. hex2 adds `@abs64`; hex3 adds `+abs32`/`~rel8`; hex4 adds
  `.byte/.word/.long/.quad`; hex5 adds `.ascii` strings and `.zero` padding;
  hex6 adds `.org` placement and labels in data directives; hex7 adds
  `label+N`/`label-N` arithmetic; hex8 adds `.equ` symbols; hex9 adds
  `.include` file composition; hex10 adds lazy forward symbols and `.`; hex11
  adds `.object`/`.global`/`.extern`, a `SODSOBJ1` object format, and a
  freestanding linker; hex12 adds a small imperative compiler; hex13 adds
  comparisons, `if`/`else`, `while`, and blocks; hex14 adds functions with
  parameters/locals, stack frames, `return`, and call/ret; hex15 adds
  string/byte-array literals, a writable data section, and `puts`; hex16 adds
  static pointer types, word arrays, scaled pointer arithmetic, typed
  loads/stores, and casts; hex17 adds typed function signatures, struct
  declarations/literals, and field loads/stores; hex18 adds nested inline
  structs with offsets/sizes, recursive literals, struct arrays, and indexed
  field access; hex19 adds alloc/free over a zeroed bump heap; hex20 adds
  lexical block scopes and a first-fit free list with block reuse; hex21 adds
  block splitting, address-ordered insertion with coalescing, and pointer
  equality; hex22 adds fnptr types, function values, and indirect calls;
  hex23 prepends a standard library (strlen/strcmp/strcpy/print_int);
  hex24 adds printf0-3 (%d/%s/%c/%%), a write builtin, and buffered
  format-then-write output; hex25 adds include composition and const
  declarations; hex26 adds global mutable cells; hex27 adds a read builtin
  and a self-hosted tokenizer written in the language; hex28 adds forward
  function prototypes and a self-hosted AST parser; hex29 adds / and % plus
  a self-hosted code generator; hex30 adds functions, parameters, stack
  frames, locals, and calls to the self-hosted generator; hex31 adds
  comparisons, if/else, and while to it; hex32 adds strings, data buffers,
  indexing, and puts; hex33 adds a bump heap, alloc/free, and byte-pointer
  arithmetic; hex34 adds structs and field access; hex35 adds constants,
  globals, statement-level calls, and unbounded data fixups; hex36 adds
  forward declarations, signature pre-scanning, call fixups, and large
  frames; hex37 adds bytes/strlen/read builtins and is self-hosting, with
  stage2 and stage3 binaries identical; hex38 adds write and a self-hosted
  image assembler, giving a self-hosted codegen/assembler pipeline that
  reproduces itself; hex39 compiles the standard library from injected
  source and adds a source-to-binary driver that reproduces itself; hex40
  adds short-circuit logical operators, unary operators, and function
  pointers; hex41 adds recursive source includes and sixteen-by-eight
  struct/field tables; hex42 adds typed and nested struct layouts plus
  for/switch/break control flow; hex43 adds continue, do/while, enums,
  and unions; hex44 adds bitwise operators and typedef aliases.
- Tests build each compiler/assembler with the previous binary, compare with
  the Python reference, assemble the next stage, and run it (`stage1`..
  `stage26`, plus the self-hosted tokenizer/parser/codegen); an include test
  composes and runs a stage from multiple files, stage10 checks dot and
  forward `.equ`, stage11 links objects, and stage12–30 cover recursion,
  strings, arrays, typed pointers, signatures, structs, nested structs,
  struct arrays, allocation, scopes, free-list reuse, split/coalesce, pointer
  equality, function pointers, the standard library, printf-style output,
  constants, include composition, global state, tokenization, parsing, and
  forward/global/struct/heap-capable native code generation and a
  self-hosting fixed point.
- Python remains the initial hex0 tool, the manifest verifier, and a reference
  linker (`link_hex11`). The remaining chain is hex53 → … → gcc/Python and
  dropping the host bridge.

## Importers

- `sods import pypi PROJECT [--version V] [--name NAME] [--json]` fetches
  `{index}/pypi/{project}/json`, selects a source distribution (never a wheel),
  and uses the index `digests.sha256` as a flat `url-fetch` origin.
- `release_from_index` is pure; `fetch_project` takes `--index-url`, so the
  tests use a local `file://` index.  Metadata falls back to `project_urls`
  and `license_expression`/classifiers.
- The emitted package uses `pyproject-build-system`, is impure on the host
  toolchain, and does not resolve PyPI dependencies.
- `sods import crates NAME` selects `max_stable_version`, uses the release
  checksum, and emits a `rust-*` package with `cargo-build-system`.
- `sods import git URL [--rev]` clones, checks out, removes `.git`, NAR-hashes
  the tree, and emits a `git-fetch` origin plus a `copy-build-system` package.
  `ensure_origin` now clones fully and checks out the commit, so a full hash
  works as well as a tag.
- `sods import hackage NAME` reads `preferred.json`, downloads the tarball to
  hash it, and emits a `ghc-*` package with `haskell-build-system`.
- crates/Hackage importers do not resolve dependencies; their build systems
  rely on the host toolchain. All index importers accept `--index-url` for
  local `file://` tests.

## Package layer and conversions

- Package definitions are pure values; `PackagePlan` in `sods.lang.plan` is the
  effectful edge that fetches origins and builds derivations. `sods/pkgs` must
  not import the store or the engine.
- **`cp -a` preserves the read-only mode of store sources.** Copying a store
  directory into the build tree can leave it `0555`, and copying that tree into
  `$out` can leave the output `0555`; `os.rename` of a read-only directory then
  fails with `EACCES`. `chmod -R u+w` after both copies fixes it.
- Shell flags are passed as a newline-separated environment value and read into
  `set --` with a `while read` loop. Expanding a space-separated variable
  normally splits `CFLAGS=-O2 -g` into two arguments; the loop preserves each
  flag.
- `Phases.skip` keeps the phase name and empties its steps. That preserves the
  C1 phase-name contract while skipping work.
- The host `/usr/bin/python3` in this environment has no `pip`, so
  `python-attrs` C3s is deferred. Its C0/C1 checks pass.
- `hello`, `zlib`, and `sqlite` build and `--check` through the package layer.
  zlib needs a custom configure phase; sqlite transcribes Guix's CFLAGS.
- `sods build hello` resolves the package, fetches the source, plans, builds,
  and writes the `.drv`.
- `Package.impure_host_toolchain` defaults to **False**. M4 conversions opt in
  explicitly. `PackagePlan` rejects a pure package with “pure builds are not
  implemented yet”; the builder model arrives with the bootstrap in M6.
- `tools/convert.py` emits `impure_host_toolchain=True` in its skeleton, so a
  generated package is actually buildable through the M4 host bridge.
- Origins are **reference-free**. `ensure_origin` passes
  `references=frozenset()` for recursive adds so the path matches the origin's
  computed path; a source tree containing a valid store path fails loudly as
  `OriginError: cannot add source: unregistered reference(s)`.
- URL, git-clone, hash-mismatch, read-source, and add-source failures are
  wrapped as `OriginError`. `sods build python-attrs` reports `sods: …` rather
  than a Python traceback.
- The purity gate also bans `sys`, `importlib`, `builtins`, `ctypes`, `gc`,
  imports of `sods.engine`/`store`/`lang`/`cli`/`daemon`, and IO-shaped
  attribute calls such as `read_text`, `write_bytes`, `urlopen`, and `run`.
- C1 now pins the actual Guix `%standard-phases` list: our GNU phase names must
  be an ordered subset of it. zlib/sqlite still reduce Guix's `out`/`static`
  outputs, and sqlite's readline input remains unrepresented.
- The purity AST gate scans `sods/pkgs/packages` only; the framework modules may
  import `pathlib` for type annotations.
- `Package` canonicalises deterministically across `PYTHONHASHSEED`; the
  hash-seed test hashes the whole package set.

## Python

- **`Map` keys are restricted** to `str`, `int`, `bytes`, `StorePath`, and
  `Hash`. Each has a unique `str()` within its type, which makes
  `(type-name, str(key))` a total order. `Text` is rejected because its
  `str()` drops context; two Texts with the same value but different context
  would tie and make `Map` equality depend on insertion order. Floats are
  rejected for the usual reproducibility reason.
- **Canonical records serialise only `compare=True` fields.** Caches and
  metadata excluded from dataclass equality are also excluded from hashes. A
  class-level `canonical_name: ClassVar[str]` overrides the qualified class
  name; a class defined inside a function is rejected because `<locals>` is not
  stable across refactors.
- `Text.fmt(template, ...)` uses the template as the complete result; the
  receiver contributes only its context, not a prefix. Use `receiver / template`
  for a prefix. This is documented and tested.
- **Renaming a read-only directory fails** with `EACCES` on Linux, even when the
  source and destination parents are writable. Stage the tree writable, rename
  it into place, then make it read-only. `mv` of a `0555` directory fails too.
- `argparse` parent parsers can silently reset a value: if the same `--store-dir`
  option appears on both a command and its nested subcommand, the nested
  parser's default can win. Keep shared options on the outer parser only, or use
  distinct destinations.
- Pytest's default import mode derives module names from the file basename, so
  two `test_nar.py` files in different directories collide. Use
  `--import-mode=importlib` (set in `pyproject.toml`).
- **f-strings discard `str` subclasses.** CPython's `BUILD_STRING` produces an
  exact `str`, so a context-carrying `str` subclass cannot survive
  `f"{value}"`. This is why `Text.__format__` raises instead of pretending.
  Use `Text / "path"`, `Text + "suffix"`, or `Text.fmt()`.
- **`string.Formatter` in Python 3.15 always calls `convert_field`**, even when
  there is no conversion (`conversion is None`). The override must return the
  value unchanged for `None` and reject only real conversions. Older Pythons
  skipped the call.
- `string.Formatter.format_field` receives the object, not a string. Numeric
  format specs (`03d`) require keeping `int` intact instead of converting to
  `Text` first.
- `dataclass_transform(frozen_default=True)` is required for basedpyright to
  understand the `@record` decorator; without it, generated `__init__` calls
  are reported as taking zero arguments.
- `dataclasses.fields()` is typed to accept a `DataclassInstance`; an `object`
  needs a `cast(Any, value)` (or a protocol) in `canon.py`.
- `PYTHONHASHSEED` changes `set` iteration order. Dict insertion order is
  stable, but canonical serialisation must sort anyway.
- `id()` and `hash()` are not stable across processes; they must never reach a
  derivation.
- Floats have no canonical rendering that is safe across Python versions and
  platforms; they are forbidden in canonical form.

## Tooling

- Environment: Python 3.15.2 from linuxbrew, venv at `.venv`.
- Poetry 2.5.3 was installed into the venv with pip; `poetry install` works and
  uses the in-project venv.
- `blackest` is a Black fork and installs a **`black`** executable; there is no
  `blackest` command. Pre-commit calls `.venv/bin/black --check`.
- basedpyright runs in `standard` mode. `extraPaths = ["src"]` is needed
  because the project uses a `src/` layout.
- import-linter's forbidden contracts **fail if the forbidden module does not
  exist**. Stub packages under `src/sods/` were created so the "core is a leaf"
  contract can run from M0 onward.
- `bwrap` is available at `/usr/bin/bwrap` on this machine.
- Neither Guix nor Nix is installed here. Guix source access is via Codeberg;
  hash oracles are via `cache.nixos.org`.

## Core hardening

- `collect_garbage([])` used to mean “delete everything”. It now raises unless
  `collect_all=True`; the CLI `sods store gc` requires `--root` or `--all`.
  An empty root set is no longer a valid implicit “all”.
- The store database carries a `Config(store_dir=…)` binding. Opening the same
  database against a different store directory raises `StoreError` instead of
  producing a partial or failing view. A custom `--store-dir` without `--db`
  can still create a fresh database bound to that store; switching back then
  fails clearly rather than corrupting the view.
- `NarDirectory` sorts entries by raw name bytes and rejects duplicate names at
  construction. Parsing an unsorted archive and dumping it again now yields the
  canonical NAR, not the original byte order.
- Doctests in the core modules are executed by `tests/test_doctests.py`, which
  uses `doctest.testmod` on `base32`, `canon`, and `values`; they run in the
  normal suite and in pre-commit.
- `LICENSE` contains GPL-3.0; `README.md` has a License section matching the
  `pyproject.toml` metadata.
- `StorePath` has no interning table. Equality is structural and the value is
  fully determined, so “identified by construction” is the accurate phrase.
- `sods hash` reports the full `OSError` rather than `error.strerror`, which can
  be `None`.

## Repository

- The working directory started empty except for `.venv`; git was initialised
  at the end of M0, with a pre-commit hook that runs black, basedpyright,
  import-linter, and pytest.- `/sods` is not writable in this environment, so store tests always pass a temp
  `--store-dir` and `--db`. `LocalStore` creates its store root in `__init__`.
- `sods store` options (`--store-dir`, `--db`) must come **before** the nested
  command: `sods store --store-dir X --db Y add PATH`.
- SQLite foreign keys are enabled per connection; `Refs` rows cascade when a
  path is deleted. `PRAGMA foreign_keys = ON` must be set on every connection.
- Store objects are made read-only; deletion goes through `make_writable` and
  `shutil.rmtree`.
- `add_text_to_store` trusts explicit references. `add_path_to_store` scans the
  source by default and re-checks the staged tree; a missing reference is an
  error, not a silently broken closure.
- Copied sources and fixed outputs reject self-references; input-addressed
  build outputs allow and record them because their path is known from the
  derivation hash.
