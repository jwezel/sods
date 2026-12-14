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
- Stage-2 recipes live in `src/sods/pkgs/modern.py`.  Pure `m4` and
  `bison` come first; glibc's configure needs bison, and bison's release
  build needs generated gnulib headers and m4.  Build bison with
  `PERL=true MAKEINFO=true`: the cross-options script assumes `/usr/bin/env
  perl`, and makeinfo is absent in the seed.  m4 uses `--disable-nls`.
- Linux 6.6 headers are built with `make headers` (not `headers_install`,
  which needs rsync), using a pure findutils because the seed has no find.
  The staged `usr/include` is copied directly into the output.
- glibc 2.41 is configured out of tree with the 6.6 headers, bison, m4,
  binutils 2.42, seed gcc-12, and python-3.11; `--enable-kernel=4.19`
  requires the 6.6 headers (the 4.14 bootstrap headers are too old).
  `make` runs in the build directory because the phase shell keeps the
  `cd` from the configure phase.  A post-install `normalize-archives`
  phase runs `ranlib -D` on real `!<arch>` files: glibc's static archives
  otherwise carry the build-time symbol-map timestamp and `--check` fails.
  `libm.a` is a linker script, so the phase checks the archive magic first.
  glibc 2.41 now rebuilds reproducibly.
- The full stage-2 GCC 12.5 is a real ELF compiler built by seed gcc-12
  with a C++11 host compiler (`gxx-bridge`), the modern sysroot, and
  binutils 2.42.  Its own runtime is still the seed glibc; it produces
  target binaries against glibc 2.41.
- GCC specs were the wrong place for runtime paths: replacing `*link`
  dropped `-shared`, so glibc's `ld.so` link failed with `_DYNAMIC`
  undefined.  The final design keeps the compiler's default specs and ships
  a separate `cc-glibc` driver.  It passes plain arguments through and adds
  `-Wl,-rpath,$glibc/lib -Wl,-dynamic-linker,.../ld-linux` only for link
  steps; compile-only invocations are untouched.
- Binutils 2.42-stage2 and glibc 2.41-stage2 are rebuilt by the stage-2 GCC.
  `glibc_stage2` uses the real `gcc` (no target specs) and the known-good
  2.42 linker; it builds and passes `--check`.  The pure base set now has
  coreutils, sed, grep, tar, bash, gawk, gzip, xz, and zstd.  Bash uses its
  bundled readline (no readline/ncurses inputs); gzip/xz/zstd use direct
  round-trip checks; every package links only store glibc and passes
  `--check`.  pkgconf 3.0.7 adds the `pkg-config` compatibility symlink;
  openssl 3.5.9 is built with pure Perl 5.38.2.  Perl needs compatibility
  `librt`/`libdl`/`libpthread`/`libutil` linker scripts and an `ld` wrapper
  that adds the modern sysroot; OpenSSL's `Configure` shebang and `CC=cc`
  are set explicitly.  Perl's output is not bit-reproducible yet, so only
  the interpreter check is enforced; OpenSSL itself is reproducible.
- Python 3.11.9-stage2 is built with `CC=cc` and `--without-ensurepip`
  against glibc 2.41 and passes `--check`.  The store name carries the
  `-stage2` suffix to avoid a planner collision with the seed-chain
  `python-3.11.9` package.
- `tests/network/test_host_independent_profile.py` builds a profile from
  the pure base and runs it under bwrap with only the store and profile
  mounted.  The bwrap command mounts `/tmp` *before* binding the store,
  otherwise the tmpfs hides the store.  Bash, coreutils, sed, Python, and
  OpenSSL run with no host `/usr`.
- The pure base runtime closure is now seed-free (14 nodes: the 13 base
  packages plus glibc).  The leaks were build metadata, not runtime code:
  glibc's own `strip` phase removes debug info that embedded the stage-2
  GCC and header paths; bash drops `lib/bash/Makefile.inc`; gzip/zstd
  wrappers use `grep` from `PATH`; Python rewrites `_sysconfigdata` and
  `config-*/Makefile` and deletes stale bytecode; Perl rewrites
  `Config.pm`/`Config_heavy.pl`/`CORE/config.h` and its `ld` wrapper drops
  borrowed rpaths in favour of the store glibc.
  `tests/network/test_host_independent_profile.py` asserts the closure has
  no `bootstrap-*`, `gcc-12`, sysroot, `cc-*`, or `binutils-2.42` markers.
- `src/sods/pkgs/stage3.py` builds the self-hosted toolchain:
  `gcc-12.5.0-stage3` (compiled by stage-2 GCC; C++ host tools come from
  `gcc-12.5.0-stage2-cxx`), a stage3 sysroot, and `glibc-2.41-stage4`
  (built by stage-3 GCC).  The stage-3 GCC closure is four seed-free nodes
  (stage-3 GCC, glibc 2.41, stage3-sysroot, sed); stage-4 glibc is a single
  self-node.  Both pass `--check`.
- GCC reproducibility needed two fixes: compile with `-frandom-seed=0`,
  and patch `gcc/genchecksum.cc` to emit a fixed PCH checksum (the
  checksum covered the pre-strip binary).  The stage-3 output ships the
  shared `libstdc++`/`libgcc_s` from the stage-2 C++ compiler with an
  rpath to its own `lib64`, so no stage-2 C++ runtime is referenced.
- `tools/build_selfhosted.py --check --verify-closure` rebuilds the
  stage-2 binutils, stage-3 sysroot/GCC, and stage-4 glibc, compares each
  registered NAR, and rejects bootstrap/stage-2 references in the final
  closures.
- `base4.py` adopts stage-4 glibc: it overrides the 13 pure base recipes
  with `_BASE4_INPUTS` (`cc-stage4`, `glibc-2.41-stage4`), plus a stage4
  sysroot and a `cc-stage4` driver.  The built closure is 14 nodes (13
  packages plus stage-4 glibc) with 0 seed nodes.
  `tools/build_stage4_base.py --verify-closure` rebuilds and asserts it,
  and `tests/network/test_stage4_base.py` checks the binaries and a
  bwrap-only profile.
- The stage-4 set is exposed through `STAGE4_REGISTRY`/`package_by_name`
  as `bash-stage4`, `coreutils-stage4`, ... and as the
  `BASE_SETS['stage4-base']` group.
  `sods install stage4-base` expands the group and records the suffixed
  registry names in the manifest, so `upgrade` resolves the stage-4
  packages rather than the converted ones.  `describe` and `remove`
  understand the group too.
- Perl's generated metadata needed extra stage-4 rewriting: replace
  `gcc-12.5.0-stage2`, `binutils-2.42`, and `glibc-2.41`, then delete the
  full stage3-sysroot path from `Config.pm`/`Config_heavy.pl`.  Otherwise
  the stage-4 closure reaches the stage-2 seed chain through Binutils.
- `BuildEngine.build` now returns immediately when every output is already
  valid (unless `--check`).  Previously it re-walked and rewrote the whole
  input graph for each root, which made the 13-root stage-4 build intractable.
  When that fast path is taken but the derivation's `.drv` is missing, it
  builds the inputs and writes the `.drv`; otherwise a parent in a clean
  store fails with `UnknownReference` for a fixed-output input.
- `selfhost.py` keeps the earlier stage-2 sysroot/`cc-stage2`/glibc-stage3
  experiment for historical comparison; `stage3.py` supersedes it.
- The public repository is `github.com/jwezel/sods` (`origin`), and both CI
  workflows have run there successfully:
  - host-matrix run 49136285390: Arch 572 passed/16 skipped, Debian
    572/16, Fedora 570/18.
  - cache-roundtrip run 49136285504: publish and consume jobs succeeded
    with only the artifact cache and public key.
  - clean-room `selfhost` run 49141670165 (2h54m): from an empty store,
    stage-3 GCC closure 4 nodes/0 seed, stage-4 glibc 1/0, and stage-4
    base 14/0.  `.github/workflows/selfhost.yml` is manual dispatch and
    uploads the build logs as an artifact.
  - run 49161119017 (3h42m) also ran `sods install stage4-base` (generation
    1) and a bwrap-only profile: bash arithmetic, coreutils 9.1, sed 4.9,
    Python 42, and OpenSSL 3.5.9 all worked without host `/usr`.
- The selfhost workflow now restores `$RUNNER_TEMP/store` and its DB from
  `actions/cache`, keyed on `src/**.py`, `tools/**.py`, and the workflow.
  Do not rebuild the three-hour chain from scratch when the cache is warm;
  changed recipes invalidate only their own derivations.
- The GHA containers use `options: --privileged`.  They allow one bubblewrap
  namespace but deny a nested one, so the two stdio transport tests use a
  collection-time nested-bwrap probe and skip there; they still run locally.
- Clean CI hosts lack `/gnu/store`, so
  `test_verify_a_real_guix_derivation_json` now shares the `HELLO_DRV`
  skip guard used by the other Guix fixture tests.
- `sods cache serve --cache DIR --listen HOST:PORT` serves the narinfo
  and NAR files with `SimpleHTTPRequestHandler`.  The signed-cache test
  publishes a path, serves it over HTTP, substitutes it into an empty
  store, and verifies the Ed25519 signature and NAR hash.
- `tools/cache_roundtrip.py` publishes a signed cache (narinfo/NAR plus a
  public key) and consumes it over localhost HTTP into a fresh store,
  checking signatures, references, file contents, and `store.verify()`.
  `.github/workflows/cache-roundtrip.yml` runs publish and consume as
  separate jobs, carrying only the cache and public key through an Actions
  artifact; the consumer never sees the publisher store or secret key.
- The signed cache is also published on the orphan branch `signed-cache`
  at `https://raw.githubusercontent.com/jwezel/sods/signed-cache/` (narinfo
  at the root, `nar/`, `public.key`).  Removing the store and running
  `sods substitute --url <base>/ --public-key sods-roundtrip:<base64>` into
  an empty store verifies the signature, references, contents, and
  `store.verify()`.  It currently carries two demo paths plus a real xz closure
  (`coreutils-9.1-stage4` + `glibc-2.41-stage4`) under
  `stage4-49185876558/`; GitHub raw caps files at 100 MB, so full-size
  closures still need object storage/CDN.
- `LocalBinaryCache.add(..., compression='xz')` writes compressed NARs
  with file hash/size in the narinfo.  Substitution now drops a narinfo
  `deriver` when its `.drv` is absent from the target store; otherwise
  `store.verify()` reports `deriver is not valid` for cache-only hosts.
- The `cache-publish` cold run (2h49m) built the toolchain and coreutils,
  pushed the real cache, and waited for raw GitHub; its consume step found
  the deriver bug.  The published cache was re-consumed locally with the
  fixed code: signature, references, `store.verify()`, and `ls 9.1` pass.
  That run failed before its post-step, so the shared `actions/cache` store
  is still cold; a future successful selfhost/cache-publish run will fill it.
- `.github/workflows/cache-consume.yml` takes a run ID, downloads
  `stage4-<id>/paths.json` and `public.key` from the signed-cache branch,
  substitutes the real closure into an empty `$RUNNER_TEMP/store`, and
  verifies it.  Run 49206441156 passed in 8s: references were coreutils and
  glibc-stage4, `store.verify()` was ok, and `ls` reported 9.1.
- The working local store is `/sods/store` (ZFS dataset
  `pool1/DATA/sods/store`), with state in `/sods/state`
  (`pool1/DATA/sods/state`).  It contains the toolchain, seed chain, and the
  13-package stage-4 base; the runtime closure of `stage4-base` is 14 nodes
  with 0 seed nodes.  The `default` profile is generation 1.  Paired ZFS
  snapshots are `@0-empty`, `@1-toolchain`, `@2-base`, `@3-profile`.
- Caddy `2.11.7` serves `/srv/sods-cache` at `https://cache.sods.test/`
  with `tls internal`; `/etc/hosts` maps `cache.sods.test` to 127.0.0.1.
  The local root CA is installed in `/etc/ca-certificates/trust-source/anchors/sods-caddy.crt`
  with `update-ca-trust`; Homebrew curl/Python need
  `CURL_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt` or
  `SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt`.
- The cache was exported with `tools/publish_stage4_cache.py --base-set
  --secret-key /home/j/.config/sods/cache.key --key-name sods-cache-1`;
  the key is mode 600 outside the web root.  `/srv/sods-cache` has 14
  signed narinfos and 14 xz NARs (30M) and exposes `paths.json`/`public.key`.
  Substitution into an empty `/sods/store` over HTTPS verified the real
  closure; all 28 cache objects returned HTTP 200 with immutable headers on
  `/nar/*` and method POST rejected with 405.
- `.github/workflows/host-matrix.yml` runs the offline suite in Debian
  trixie, Fedora, and Arch containers (Arch stands in for CachyOS's
  package base).
- `hello` 2.12.3 is the first pure converted package: builder is
  `bootstrap-binaries`, inputs are the seed bash/binutils/glibc/headers/
  sysroot plus `gnu-make` and `gcc-12`, and the sandbox has no host `/usr`.
  Its interpreter is the store `bootstrap-sysroot` loader and `ldd` resolves
  only store paths.  The seed has no `diff`, so the upstream check suite is
  replaced by a direct `Hello, world!`/`--version` check; the full suite can
  return once a pure diffutils exists.  The generic package build test no
  longer includes `hello` because it would rebuild the whole bootstrap chain;
  `tests/network/test_build_hello_pure.py` uses a prepared store instead.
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
  remote build followed by a local copy.  The optional TLS listener uses a
  pre-shared token over the same JSON frames; clients act as the daemon user.
- `sods system image` writes a deterministic newc cpio initramfs, a rootfs
  tree, and a GRUB ISO.  It accepts a kernel image and a rootfs tree (the
  static bootstrap userland works); `/init` prints `SODS_BOOT_OK` and starts a
  shell.
- `linux` builds 6.6.30 with tinyconfig plus initramfs, devtmpfs, serial, and
  scripts/binfmt options.  It compiles with gcc-12 via a wrapper around the
  real `x86_64-pc-linux-gnu-gcc-12.5.0`; `-idirafter` keeps the sysroot's UAPI
  headers behind the kernel's own.  `binutils-2.42`, `bison`, `flex`, `bc`,
  `findutils`, `zlib`, and `libelf` are source-built packages used by the
  kernel.  Bison 3.8.2 needs `-DO_BINARY=0 -DO_TEXT=0`,
  `-DGNULIB_defined_F_DUPFD_CLOEXEC=0`, and the
  `posix_spawn_file_actions_addchdir` alias to build against the available
  glibc.  The image boots under QEMU 11.1.4 and `/init` prints
  `SODS_BOOT_OK`; the test runs when `SODS_TEST_KERNEL` and
  `SODS_TEST_ROOTFS` name the built kernel and rootfs.
- `sods c4 compare` builds a package with Guix, runs
  `guix hash -r --format=nix-base32`, and compares that NAR hash with the SODS
  path's `dump_path` hash.  Do not hash `guix archive --export`: the stream
  starts with an eight-byte count and ends with a signature, so it is not a raw
  NAR.  `guix build` prints every output, but declaration order is not
  guaranteed (make prints `-debug` first), so take the shortest store basename
  for `out`; `--output NAME` selects a named output by its `-NAME` suffix.
  When several
  packages share a name (`sqlite` vs `sqlite-next`), pin the version in the
  spec (`sqlite@3.39.3`).
- Measured C4 against Guix commit `9c91d4c` for `hello` 2.12.3, `zlib` 1.3.1,
  and `sqlite` 3.39.3; all three NAR hashes differ.  The phase/output gaps are
  closed: the trees match except for binaries (host interpreter and build id)
  and the store prefix in `.pc`/`.la` files.  The conversions use a host
  toolchain and `/tmp/sods-c4-store`, so C4 needs identical derivations and
  store paths from a full bootstrap.
- `sods drv guix FILE` reads a real Nix/Guix `Derive(...)` ATerm and reproduces
  its output paths.  The store-path formula already matched Guix
  (`makeStorePath` prints `:sha256:` and XOR-folds the digest into 20 bytes).
  The derivation hash is subtle: a derivation's *own* hash masks its output
  paths and output-valued env entries, while *input* derivations hash with
  their real output paths.  Fixed outputs hash
  `fixed:out:[r:]<algo>:<hash>:<path>`; args keep their order, but env keys,
  sources, inputs (keyed by hex hash), and outputs are sorted.  The ATerm
  serialiser must not sort args; doing so was the one bug that broke the
  verification.
- `Hash.hexdigest` is a property, not a method.  Calling `.hexdigest()` makes
  basedpyright report "Object of type str is not callable" at the receiver.
- `sods drv guix --emit` round-trips a real Guix `.drv` byte-for-byte, and
  `--json` exposes builder/args/env/inputs/sources.  The content gap is the
  builder: Guix's `hello` uses a Guile 3.0.9 builder with 23 input derivations,
  while SODS uses `/bin/sh` with no input derivations.  Strict C4 for Guix
  GNU-build-system packages needs Guile and the full bootstrap closure, which
  conflicts with the seed's no-Guile rule.
- The GNU build system now mirrors Guix's post-install phases: `strip`
  (`--strip-unneeded --enable-deterministic-archives` for ELF and ar files),
  `make-dynamic-linker-cache` (an `ldconfig` cache from `ldd` results),
  `install-license-files` (licence files into `share/doc/<name>-<version>`),
  and `compress-documentation` (gzip for Info and man pages unless a zstd
  input is declared, plus removal of `share/info/dir`).  The engine exports
  `SODS_OUTPUTS` as newline-separated
  output paths and `SODS_PACKAGE` as `name-version`; the scripts loop over the
  outputs instead of assuming `$out`.
- `zlib` and `sqlite` declare `("out" "static")` and move their `.a` into the
  static output.  sqlite also sets `ac_cv_header_zlib_h=no` so the host's
  zlib.h does not leak a `-lz` into its `.la`/`.pc`; Guix's sqlite has no zlib
  input.  Its readline input is still unrepresented.
- `gzip` 1.14 skips the test suite (as Guix does), passes
  `ac_cv_prog_LESS="less"`, and adds a post-unpack phase that rewrites
  `gunzip.in`'s `exec 'gzip'` to the absolute `$out/bin/gzip`.  The phase name
  is `use-absolute-name-of-gzip`, matching Guix.
- `sed` 4.9 is a plain GNU build; its upstream tests run with the host Perl and
  pass under the sandbox.
- `grep` 3.11 passes `--enable-perl-regexp`, uses the host pcre2, and adds two
  Guix phases: an inline `grep-timing-sensitive-test.patch` applied after
  unpack (the old hunk still applies with fuzz 2) and `fix-egrep-and-fgrep`,
  which rewrites `exec grep` to the absolute `$out/bin/grep`.  Keeping the
  patch inline avoids file IO in the pure package module.
- `diffutils` 3.12 is a plain GNU build whose upstream tests run and pass in
  the sandbox.
- `which` 2.21 is a plain GNU build with upstream tests; on this host
  `which sh` resolves to `/usr/bin/sh`.
- `tar` 1.35 keeps both Guix patches inline: the testsuite patch skips three
  unreliable `unlinkat` tests, and the sparse patch removes the nonportable
  "all zeroes" check.  `set-shell-file-name` rewrites `/bin/sh` to `/bin/bash`,
  and `--disable-acl` is a host-bridge addition because the host's
  `sys/acl.h` declares incompatible `acl_*_at` signatures.  The 222-test
  upstream suite passes; 22 tests skip as designed.
- `findutils` 4.10.0 applies Guix's one-line `localstatedir` patch inline
  (the install hook would create `/var`) and passes `--localstatedir=/var`.
  Upstream tests run and pass; `find`/`xargs` are exercised by the network
  build test.
- `lzip` 1.25 comes from Savannah (`mirror://savannah/lzip`), not ftp.gnu.org.
  It is a plain GNU build with upstream tests.
- `ed` 1.21 uses `.tar.lz`, so `UNPACK_SCRIPT` pipes `*.tar.lz` through
  `lzip -dc`.  `lzip` is a real `native_inputs` entry, which puts its `bin` on
  PATH; `CC=gcc` and the test-suite shebang rewrite match Guix.
- `patch` 2.8 uses `ed` as a real `native_inputs` entry, so its upstream test
  suite can run.  This is a real package dependency edge, not a host tool.
- `bzip2` 1.0.8 has no `configure` script, so configure is `true` and install
  is `make install PREFIX="$out"`.  It builds `Makefile-libbz2_so`, installs
  the `libbz2.so` symlink chain, moves `libbz2.a` to the static output, and
  rewrites `/bin/rm` in `bzdiff`.  The Makefile `all` target runs tests and
  `check` runs them again.
- `make` 4.4.1 passes `--without-guile` because the host has Guile but the seed
  avoids it.  Guix's `make-impure-dirs.patch` is omitted: the host bridge
  exposes `/usr`, and the patch makes make's own `.INCLUDE_DIRS` test fail.
  Only `out` is produced, not Guix's `debug` output.
- `file` 5.46 is a plain GNU build with upstream tests.  Its source is on
  `astron.com`, not a GNU mirror; prefer `https://astron.com/pub/file/...` and
  keep `ftp.astron.com` as a fallback.
- `zstd` 1.5.7 has no configure script, so its build, check, and install
  phases call make directly with `prefix=$out`, `libdir=$lib/lib`,
  `includedir=$lib/include`, and `HAVE_LZMA=0 HAVE_LZ4=0 HAVE_ZLIB=0`.
  Its static library moves to the `static` output with `cp` rather than
  Guix's hardlink: each output is a separate bind mount, so hardlinks fail
  with EXDEV.  The pkg-config prefix is retargeted at the `lib` output and
  the upstream test suite passes.  The pinned Guix checkout also defines
  1.5.6, but `guix` resolves the package name to 1.5.7, so SODS converts
  1.5.7 to keep the C4 measurement version-matched.
- The documentation phase uses a converted `zstd-*` directory from
  `SODS_INPUTS` when a package declares it, and otherwise `gzip --best
  --no-name`.  The host-zstd fallback was removed for Guix parity, and all 27
  GNU packages were rebuilt in one batch.  Man pages are `.gz` everywhere
  except `tar`, which declares `native_inputs=(zstd,)`; its build log records
  `compressing man pages ... with /tmp/sods-c4-store/...-zstd-1.5.7/bin/zstd`
  and its `tar.1.zst` recompresses identically with that store binary.  This
  is a deliberate wiring demonstration: Guix's tar recipe does not take zstd,
  so a Guix build would use gzip there.
- Removing the host fallback changed every GNU derivation (and therefore every
  self-referential store path), so every C4 row was re-measured after the
  batch.  The fresh `sqlite` static comparison resolves Guix's static output
  at `0vz0fyj8vir92ynwpd65qg6brrlrnq6blwz68mnhb2szzviz2w2d`; the previous
  table value was stale.  `gzip` and `tar` rebuild reproducibly under the new
  compressor rule.
- `readline` 8.2.13 applies the 13 Guix patches (vendored with hashes) plus
  the link-ncurses patch.  It takes the converted `ncurses` as a native
  input and records the store ncurses directory in its RUNPATH.  Bash takes
  both `readline` and `ncurses` as native inputs, so `libreadline`,
  `libhistory`, and `libncursesw` all resolve inside the store.
- `ncurses` 6.2.20210619 starts from the 6.2 tarball and applies Guix's
  upstream rollup patch (`ncurses-6.2-20210619-patch.sh.bz2`, fetched from
  `invisible-mirror.net` with the pinned hash), so `ncursesw6-config
  --version` reports 6.2.20210619.  It is the wide-character build
  (`--enable-widec`, `--includedir=$out/include`, `--enable-overwrite`)
  with Guix's non-wide compatibility links (`libncurses.so` is an
  `INPUT (-lncursesw)` linker script).  The C++ binding and Ada binding are
  disabled because the host GCC 16 headers break the 2021 C++ binding.
  Man pages go to the separate `doc` output via `--mandir`; the
  `remove-unneeded-shebang` phase keeps the doc path and bootstrap shell out
  of `ncursesw6-config`.  Its man pages arrive pre-gzipped with build
  timestamps, so a local `reset-gzip-timestamps` phase zeroes the embedded
  mtime before `compress-documentation`; without it the output is not
  reproducible.  Guix also disables the test suite (ncurses has no `check`
  target), and `make-dynamic-linker-cache` is skipped to match it.
- `bc` 1.07.1 is the kernel-tool version, not the pinned Guix `bc` 1.08.2.
  Its `fix-libmath_h` script calls `ed`, so the converted `ed` package is a
  native input and the plan puts its `bin` on PATH.  C4 against pinned Guix is
  therefore a version-mismatched measurement.
- `m4` 1.4.19 needs `-std=gnu17` on GCC 16: the compiler defaults to C23, and
  gnulib's `[[nodiscard]]` placement in `gl_oset.h` is rejected.  Guix's test 5
  is disabled via `sed 's/4 5 6/4 6/'`; the rest of the suite passes.
- `flex` 2.6.4 is a plain GNU build; the host bison and m4 run its upstream
  tests.  It installs `flex`/`flex++` but no `lex` symlink, matching Guix.
- `bison` 3.8.2 uses the standard GNU build and the same gnulib
  compatibility defines as the kernel bison: `-DO_BINARY=0 -DO_TEXT=0`,
  `-DGNULIB_defined_F_DUPFD_CLOEXEC=0`, and the
  `posix_spawn_file_actions_addchdir` alias.  Its upstream suite passes.
- `bash` 5.2.37 uses the 5.2 tarball plus all 37 Guix patches, vendored under
  `src/sods/pkgs/patches/bash-5.2/` with their hashes checked at definition
  time.  The pgrp patch is inline and all patches apply with `-p0`.  GCC 14
  needs `-std=gnu89` and the implicit-declaration pointer-cast downgrades;
  tests are disabled as in Guix.  The build links the converted readline and
  ncurses from the store and installs a `bin/sh -> bash` symlink.
- `gawk` 5.3.0 needs `CFLAGS=-Wno-error=incompatible-pointer-types` for the
  intentional `io.c` function-pointer cast under GCC 14.  The test suite
  passes; the charset tests skip because the host lacks fr_FR/ru_RU/ja_JP
  locales.  Guix uses its `bash` input for `io.c`; the host `/bin/sh` is used
  here.
- `coreutils` 9.1 runs its 633-test main suite with 0 failures.  The host
  bridge skips the five `chgrp` tests and the gnulib `test-stdalign`/chown
  tests: `chgrp` needs multi-group membership that the sandbox lacks, and
  `test-stdalign` conflicts with the host headers.  The gnulib suite otherwise
  runs (369 tests, 3 skipped).
- `sods verify PACKAGE` builds, rebuilds with `check=True`, and reports the
  output paths plus `reproducible yes/no`; `--json` emits the same data.
- `sods system image --init FILE` replaces the shell `/init`.  `src/sods/init.c`
  is a freestanding x86_64 init (raw syscalls, no libc) built by the
  source-built gcc-12 with `-nostdlib -static -fno-pie -no-pie`.  It aligns
  the stack before entering C, prints `SODS_BOOT_OK`/`SODS_C_INIT`, reads
  `/etc/sods/services`, forks `/bin/sh -c` for each enabled command, and prints
  `SODS_C_SERVICES_DONE`.  A `restart=1` service gets a supervisor child that
  loops the command with a one-second `nanosleep`; the QEMU test sees repeated
  output.
- `sods system image --userland DIR` (repeatable) copies a converted
  package's `bin`/`sbin` over the seeded rootfs and installs the `ldd`
  closure.  Binaries keep their symlinks (`bin/sh -> bash`); libraries are
  copied by content under the SONAME the binary requested, because
  preserving the store symlink alone leaves a broken link.  Libraries go to
  both `/usr/lib` and `/usr/lib64` with `/lib -> usr/lib`: the host glibc
  default path is `/usr/lib`, while the bootstrap glibc 2.18 loader uses
  `/usr/lib64`.  For an absolute interpreter line, use the path the binary
  names, not the host loader `ldd` resolved; otherwise the image ships the
  host loader against the source glibc and segfaults.
- The C init passes `PATH=/bin` and
  `LD_LIBRARY_PATH=/usr/lib:/usr/lib64`.  The host-toolchain QEMU test boots
  converted bash plus coreutils with a decoy `bin/sh` and needs `-cpu max`
  because the host loader uses newer x86-64 instructions.
- `tools/build_seed_userland.py` plans ncurses, readline, bash, sed, grep,
  and tar with `PackagePlan(cc=SEED_GCC)` and exposes the seed store through
  `BuildEngine(extra_ro_binds=...)`.  The seed gcc's sysroot provides the
  source-built bootstrap glibc; the resulting binaries name
  `/tmp/sods-seed-store/.../ld-linux-x86-64.so.2`, which the image carries.
  The QEMU test boots this set with the default QEMU CPU, so no host libc or
  host ISA is required.  Coreutils 9.1 is omitted: its gnulib does not
  compile against the 2013 glibc headers.  Grep (PCRE and two gnulib tests)
  and tar (one numeric-owner test) need overrides/skipped checks on that
  glibc; both binaries still build and run.
- The generated GRUB `sods.iso` boots under QEMU (`-cdrom ... -boot d`) and
  reaches `SODS_BOOT_OK` with the source-built 6.6.30 kernel.  The test is
  gated on `grub-mkrescue` and `qemu-system-x86_64`.
- `sods system image --config DIR` merges the config tree's `etc` over the
  assembled rootfs.  `--os CONFIG.py` builds the operating-system value first
  (same package/manifest/GC-root path as `sods system build`) and merges its
  tree, so one command goes from a declarative config to a boot image.  The
  QEMU service test uses the config path: the rootfs supplies only `bin/sh`
  and `bin/sleep`, and the config supplies `/etc/sods/services`.
- `sods system build` writes `/etc/sods/services` as
  `enabled|name|restart|command` lines in addition to `services.json`.  The
  image `/init` starts enabled commands with `/bin/sh -c`, prints
  `SODS_SERVICE_STARTED <name>` and `SODS_SERVICES_OK`, and reaps children;
  `restart=1` loops the command with a one-second delay.  Three-field legacy
  lines are still accepted.  `Service.requires` dependencies are validated and
  topologically ordered at config-build time, so the file order is the start
  order.  It falls back to `/bin/sh` when no service is enabled.
  `_assemble_rootfs` copies the source `etc` tree so the service file reaches
  the initrd.
- Builds get a private `--tmpfs /tmp`.  The findutils xargs signal test writes
  to the literal `/tmp` rather than `TMPDIR`; without the tmpfs it passed only
  when the store happened to live under `/tmp` (because the store parent dirs
  created `/tmp`), and failed for a store under `/home`.
- `ftp.gnu.org` is occasionally unreachable from this environment even though
  other hosts work.  GNU package sources, the bootstrap chain, and the network
  tests now try `mirrors.kernel.org/gnu/...` first and keep `ftp.gnu.org` as a
  fallback; the fixed-output hashes are unchanged.
- The seed origins also advertise a Guix substitute NAR on
  `https://bordeaux.guix.gnu.org/nar/lzip/<store-path>`.  `ensure_origin` tries
  those NARs first (lzip decompress, `parse_nar`, `restore_node`), so the seed
  and the full network suite survive both `alpha.gnu.org` and `ftp.gnu.org`
  outages.  The NAR is content-addressed and hash-checked like a tarball.
- `xz` 5.4.5 follows the zlib pattern: it declares `("out" "static")`, moves
  `liblzma.a` into the static output after install, and clears
  `old_library='liblzma.a'` in `liblzma.la`.  Upstream tests run and pass.
- The `/tmp` tmpfs has `nr_inodes=1048576`.  Repeated network suites (the seed
  chain plus gcc) exhaust inodes even with free bytes, and builds then fail with
  "No space left on device".  Run long suites with `TMPDIR` on the large
  `/home` filesystem, and clear stale `/tmp/pytest-of-*` trees (sudo is
  available) before a full run.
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

- `sods bootstrap` manages five pinned tarballs from Guix's
  `gnu/packages/bootstrap.scm` at commit
  `9c91d4c7849d4436b08ac07b28ad185cbd53575c`: `bootstrap-binaries` (static
  userland), `bootstrap-linux-headers`,
  `bootstrap-binutils`, `bootstrap-glibc`, and `bootstrap-gcc`.  Their base32
  SHA256 hashes are copied verbatim from Guix.
- `fetch` stores the tarballs as flat fixed outputs; `verify` re-hashes the
  store copies; `seed` writes `seed.json` and downloads the tarballs into a
  directory; `unpack` extracts one tarball.  The seed contains no hex sources.
- `src/sods/pkgs/bootstrap.py` unpacks the seed with the seeded
  `bash`/`tar`/`xz`.  `bootstrap-binaries` is the only impure extraction step
  (host `tar`); every later package is a pure build whose `builder` is
  `bootstrap-binaries`.
- The glibc tarball's linker scripts contain
  `/nix/store/eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee-glibc-2.18` placeholders; the
  `bootstrap-glibc` package rewrites them to `$out/lib`.  `bootstrap-gcc`
  wraps `gcc`/`g++` with `-I$glibc/include -B$glibc/lib`, an rpath, and the
  glibc dynamic linker.
- `PackagePlan` supports pure builds: a package with `builder=<package>` runs
  `<output>/bin/bash`, and `PATH` plus `SODS_INPUTS` (`name=<output>` lines)
  are derived from its inputs.  A package without a builder and without
  `impure_host_toolchain` is rejected.
- Pure source builds get `/bin/sh` and `/bin/bash` as bwrap symlinks to the
  seeded bash (`SODS_SHELL`).  Without this, autoconf `#!/bin/sh` scripts and
  make's default `SHELL=/bin/sh` fail in the store-only sandbox.
- GNU Make 4.4.1 is the first source-built tool.  Its configure needs
  `--disable-dependency-tracking` when no make exists yet; `./build.sh`
  bootstraps the binary and `./make install` installs it.  `--without-guile`
  keeps Guile out of the build entirely.
- GCC 4.9.4 is built with the bootstrap toolchain.  Its build generators are
  compiled as C++ by the bootstrap g++, so `CXXFLAGS=-fpermissive` is needed
  for `genautomata.c`/obstack conversions.  The bootstrap binutils 2.23.2
  cannot use `--sysroot`, so the target uses an absolute native header
  directory plus `CFLAGS_FOR_TARGET="-B... -L..."` for the sysroot start files
  and libc.  `bootstrap-sysroot` merges the bootstrap glibc include and
  Linux-libre headers plus glibc libraries into `usr/include` and `usr/lib`.
- GCC's install scripts use `cmp`, which the Guix static userland lacks;
  `sods-build-utils` provides a `cmp` shim implemented with `sha256sum`/`cut`.
  Missing `perl`, `pod2man`, and `find` are tolerated by the GCC build.
- GCC 5.5.0 is built with gcc-4.9 (C) and the bootstrap g++ 4.8.2 (C++
  host generators).  `libcc1` fails on an exception-specifier mismatch between
  ansidecl and the bootstrap glibc headers; build only `all-gcc` and
  `all-target-libgcc`, and install only `install-gcc install-target-libgcc`.
  Building C++ too provides g++ 5.5 and libstdc++ for the next stage.
- GCC 7.5.0 needs a C++11 host compiler.  g++ 4.8 rejects glibc 2.18's
  exception specifications in `system.h`; g++ 5.5 accepts them.  The gcc-5
  static `libstdc++.a` is incomplete (only compatibility objects), so gcc-7
  strips `-static-libstdc++` from the generated Makefile and links the host
  tools dynamically against gcc-5's shared libstdc++.
- `SODS_INPUTS` carries both `name=path` and `store_name=path` lines.  The
  store-name lines let gcc-10 name gcc-7 and gcc-5 separately even though
  both packages are called `gcc`.
- GCC 10.5.0 is built with gcc-7 (C) and g++ 5.5 (C++), the same dynamic
  libstdc++ workaround, and only `all-gcc`/`all-target-libgcc`.
- GCC 12.5.0 is built with gcc-10 (C) and g++ 5.5 (C++), the same dynamic
  libstdc++ workaround, and only `all-gcc`/`all-target-libgcc`.
- Python 3.11.9 is built with gcc-12, `--with-ensurepip=no`, and
  `--disable-test-modules`.  The bootstrap glibc tarball lacks
  `libpthread_nonshared.a`; the glibc package creates an empty archive so the
  `libpthread.so` linker script resolves.  Python builds without zlib, SSL,
  and the other optional external modules.
- The Guix seed executables (`bash`, `mkdir`, `tar`, `xz`) are pinned as
  recursive fixed outputs with executable mode.  Codeberg's raw URL at commit
  `44f07d…` serves them; the cgit URL remains as a fallback.  Their recursive
  hashes include the executable bit, so `ensure_origin` chmods before hashing.
- `Package.fixed_origin` turns such an executable into a fixed-output
  derivation; `BuildEngine` realizes it from the store instead of running a
  builder.  `bootstrap-binaries` uses the seeded bash as its builder and the
  seeded xz/tar with `needs_source_dir=False`; it is now a pure build.
- The hex0…hex52 ladder was removed after the Guix seed replaced it; the last
  ladder commit is the `hex-ladder-final` tag.  The remaining M6 work is a
  bootable image and C4 measurements.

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
- `hello`, `zlib`, and `sqlite` build and `--check` through the package layer,
  including stripping and documentation compression.  zlib needs a custom
  configure phase; sqlite transcribes Guix's CFLAGS and disables host zlib.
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
- C1 pins the actual Guix `%standard-phases` list: our standard phase names
  must keep Guix's relative order.  Package-specific phases such as
  `move-static-library` are allowed on top of the standard list.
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
