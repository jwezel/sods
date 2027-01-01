# SODS — Implementation notes

Validated behavior and development notes for SODS, organized by subsystem.
Architecture lives in [`DESIGN.md`](DESIGN.md); public cache operations live in
[`OPERATIONS.md`](OPERATIONS.md). Internal deployment notes are kept outside
the repository.

---

## Store paths and hashing

- `base32.decode` validates the encoded length before indexing. The byte length
  is `len * 5 // 8` (a floor); malformed short inputs can otherwise write past
  the bytearray. `decode` checks `len(text) == encoded_length(byte_length)`, and
  rejects non-canonical trailing bits.
- Store directories are validated segment-wise. A single regex accepted
  paths such as `/sods/../store` or `//store`; those are rejected because the
  store directory is hashed and is the deletion root.
- `Hash` normalizes its algorithm in `__post_init__`; `Hash.parse` raises
  `SodsError` for unknown algorithms. `Hash.hexdigest` is a property, not a
  method.
- Derivation hashing is computed over a **hash form**, not the `.drv` text:
  input-addressed output paths are masked, and input derivations are replaced
  by their own hashes. Input entries are sorted by hash key then requested
  output names; sorting by the original `.drv` path is wrong because input
  order can change with the store directory. Outputs are sorted by name.
- The hash is independent of input `.drv` paths, but not of the store
  directory: `input_srcs`, fixed output paths, and store paths in the builder,
  args, or environment remain store-dir sensitive.
- `allowed_references` must be an input source or requested input output and is
  included in the `.drv` path's references; otherwise the `.drv` could mention
  a path that GC collects.
- Fixed-output derivations include their content-addressed output path in the
  hash; input-addressed derivations mask theirs. Policy fields (`substitutable`,
  `timeout`, `cores`, `local-build`, `sandbox`) are excluded from the output
  hash but included in `.drv` identity.
- `.drv` text loses `Text` context on read; context is recoverable from
  `inputDrvs`/`inputSrcs`. Canonical serialisation ignores context, so
  re-serialising a read derivation is byte-stable.
- Self-references are rejected in `DerivationGraph.add` for a derivation's own
  outputs. At the store level, input-addressed build outputs may self-reference;
  copied sources and fixed outputs reject it.
- NAR uses an 8-byte little-endian length prefix for every string, with
  zero-padding to 8 bytes. The archive begins with `nix-archive-1`; regular
  files may carry an `executable` marker before `contents`; directory entries
  are sorted by raw name bytes; symlink targets are stored as strings.
- `NarHash` is the SHA-256 of the uncompressed NAR. `FileHash` in a narinfo is
  the hash of the compressed file. `CA:` carries the original content hash, not
  the inner fixed-output hash.
- The store-path recipe is
  `sha256(type + ":" + "sha256:<hex>" + ":" + store_dir + ":" + name)`,
  XOR-folded to 20 bytes and base32-encoded. The inner hash includes the
  `sha256:` prefix. The outer hash part is 20 bytes, not a full SHA-256 digest.
- Flat fixed-output type: `fixed:out:sha256:<file-hex>:`. Recursive:
  `fixed:out:r:sha256:<nar-hex>:`. Recursive SHA-256 uses type `source`.
- A captured `cache.nixos.org` narinfo is used as an external store-path oracle
  (`tests/core/test_storepath.py`); a NAR captured from the same cache is used
  as a byte-for-byte NAR oracle (`tests/store/test_nar.py`).

---

## Build engine and sandbox

- `bwrap --ro-bind / /` makes the root read-only and cannot create new mount
  points. Bind destinations must already exist; create output placeholders in
  the store and bind the host build directory over an existing directory such
  as `/mnt`.
- Pure builds bind the store and their declared inputs. The impure host bridge
  additionally binds `/usr` and `/etc` and creates `/bin`, `/sbin`, `/lib`, and
  `/lib64` symlinks into `/usr`; its sandbox view is limited to the store plus
  those declared host paths.
- The sandbox build directory must be deterministic. GCC embeds the compilation
  directory in DWARF; binding the host temp directory at `/mnt` with
  `HOME`/`TMPDIR`/`PWD`/`NIX_BUILD_TOP` set to `/mnt` fixed non-reproducible
  outputs.
- Outputs are staged in `<store>/.sods-output-<uuid>/<name>` and bound over
  final placeholders. After a build, remove placeholders, rename staging into
  place, scan references, and register.
- Use `--clearenv` and `--setenv` for the sandbox environment and pass `env={}`
  to the bubblewrap process itself.
- `NullSandbox` refuses to build rather than running unsandboxed. The host
  bridge requires `impure_host_toolchain=True` and `substitutable=False`.
- Output references must be in the declared set (input sources, requested input
  outputs, own outputs). Scanning only against all valid store paths allowed
  undeclared copies and is rejected.
- `register_paths` inserts all `ValidPaths` rows before `Refs` rows, so
  sibling-output references in multi-output derivations work.
- The engine writes every `.drv` after building inputs. `PathInfo.deriver` is
  checked by `verify`; a missing `.drv` is an error.
- `BuildEngine.build` returns immediately when all outputs are valid unless
  `--check`. If the `.drv` itself is missing, it builds inputs and writes the
  `.drv` first; a clean store otherwise fails with `UnknownReference` for a
  fixed-output input. This fast path makes multi-root builds practical.
- The GNU build system post-install phases include `strip`, linker-cache
  creation, licence files, documentation compression, and `share/info/dir`
  removal. The engine exports `SODS_OUTPUTS` (newline-separated output paths)
  and `SODS_PACKAGE` (`name-version`).
- Pure source builds get `/bin/sh` and `/bin/bash` symlinks to the seeded shell
  (`SODS_SHELL`); autoconf and make expect them to exist.
- The engine exports the library directories of the input derivation closure
  (`lib`, `lib64`) on `LD_LIBRARY_PATH`, breadth-first so direct inputs win,
  skipping directories that provide `libc.so.6`. Build tools from inputs
  (cmake, meson) link against their own dependency libraries, and SODS
  outputs carry no RUNPATH, so the loader otherwise falls back to the host
  library (cmake failed with `OPENSSL_3.2.0 not found` from host libssl).
  This is computed at build time and does not change derivation hashes.

---

## Self-hosted base

- Stage 2 lives in `src/sods/pkgs/modern.py`. Pure `m4` and `bison` come first;
  glibc's configure needs bison, and bison's release build needs generated
  gnulib headers and m4. Build bison with `PERL=true MAKEINFO=true` and m4 with
  `--disable-nls`.
- Linux 6.6 headers use `make headers` (not `headers_install`, which needs
  rsync), with pure findutils because the seed has no `find`.
- glibc 2.41 is configured out of tree with the 6.6 headers, bison, m4,
  binutils 2.42, seed gcc-12, and Python 3.11; `--enable-kernel=4.19` needs the
  6.6 headers. `make` runs in the build directory because the phase shell keeps
  the `cd` from configure.
- glibc's `normalize-archives` phase runs `ranlib -D` on real `!<arch>` files;
  otherwise static archives carry build-time symbol-map timestamps. `libm.a` is
  a linker script, so check the archive magic first.
- Stage-2 GCC 12.5 is built with a C++11 host compiler (`gxx-bridge`), the modern
  sysroot, and binutils 2.42. Runtime paths belong in a driver wrapper
  (`cc-glibc`/`cc-stage4`), not in GCC `*link` specs: replacing `*link` drops
  `-shared` and breaks glibc's loader link.
- The pure base packages (coreutils, sed, grep, tar, bash, gawk, gzip, xz, zstd,
  pkgconf, openssl, perl, python) are reproducible and link only store glibc.
  Bash uses bundled readline. Perl needs compatibility `librt`/`libdl`/
  `libpthread`/`libutil` linker scripts and a sysroot-aware `ld` wrapper;
  OpenSSL uses Perl's explicit shebang and `CC=cc`.
- The base closure is seed-free: glibc's `strip` phase removes debug info with
  stage-2 compiler/header paths; bash drops `lib/bash/Makefile.inc`; gzip/zstd
  wrappers use `grep` from `PATH`; Python rewrites `_sysconfigdata`/config
  Makefiles and drops stale bytecode; Perl rewrites `Config.pm`,
  `Config_heavy.pl`, and `CORE/config.h` and its `ld` wrapper drops borrowed
  rpaths.
- `tests/network/test_host_independent_profile.py` builds a profile and runs
  it under bwrap with only the store and profile mounted. Mount `/tmp` before
  binding the store or the tmpfs hides the store.
- `src/sods/pkgs/stage3.py` builds `gcc-12.5.0-stage3` (compiled by stage-2 GCC;
  C++ host tools from `gcc-12.5.0-stage2-cxx`), stage3-sysroot, and
  `glibc-2.41-stage4` (compiled by stage-3 GCC). Stage-3 GCC closure is four
  seed-free nodes; stage-4 glibc is a single self-node. Both pass `--check`.
- GCC reproducibility needs `-frandom-seed=0` and a patched
  `gcc/genchecksum.cc` that emits a fixed PCH checksum (the checksum covers the
  pre-strip binary). The stage-3 output ships shared `libstdc++`/`libgcc_s`
  from the stage-2 C++ compiler with an rpath to its own `lib64`.
- `base4.py` overrides the 13 pure recipes with `_BASE4_INPUTS` (`cc-stage4`,
  `glibc-2.41-stage4`), a stage4 sysroot, and a `cc-stage4` driver. Its closure
  is 14 nodes with 0 seed nodes; `tools/build_stage4_base.py --verify-closure`
  asserts it and `tests/network/test_stage4_base.py` checks binaries and a
  bwrap-only profile.
- Perl's stage-4 metadata needs extra rewriting: replace `gcc-12.5.0-stage2`,
  `binutils-2.42`, and `glibc-2.41`, then delete the full stage3-sysroot path
  from `Config.pm`/`Config_heavy.pl`. Otherwise the closure reaches the seed
  chain through Binutils.
- The stage-4 set is exposed through `STAGE4_REGISTRY`/`package_by_name` as
  `bash-stage4`, `coreutils-stage4`, … and as `BASE_SETS['stage4-base']`.
  `sods install stage4-base` expands the group and records suffixed manifest
  names; `describe`, `remove`, and `upgrade` understand it.
- `tools/build_selfhosted.py --check --verify-closure` rebuilds stage-2 binutils,
  stage-3 sysroot/GCC, and stage-4 glibc and verifies closures.

---

## Daemon and remote builders

- The daemon is a multi-user Unix socket server. The socket directory is
  `0700`; `--socket-group` makes a new directory `0750` group-owned and the
  socket `0660`. `SO_PEERCRED` plus `SO_PEERGROUPS` identifies peers; default
  access is the daemon's own UID, with `--allow-uid`, `--allow-group`,
  `--no-same-user`, and admin controls for GC. Linux-only.
- The daemon runs builds: clients register the derivation graph, then call
  `DaemonStore.build`; the server reloads and runs `BuildEngine` there.
  `--build-user NAME:UID:GID` runs builds as an unprivileged user (requires a
  root daemon), chowning staging and outputs back without following symlinks.
- The daemon sets `umask 022`; store paths are world-readable, the SQLite DB is
  `0600` and private. `add_path_to_store` streams a NAR or flat bytes; the
  daemon never reads a client-named path. Uploads are bounded by
  `--max-upload-bytes` (default 256 MiB).
- Threaded request handling uses one connection per worker with a connection
  cap, read timeouts, JSON-object validation, and `LockedStore` serialisation.
  A build lock serialises builds and excludes GC; daemon CLI SQLite uses
  `cross_thread=True`.
- `bind()` is separate from `serve_forever()`; binding refuses a live daemon,
  removes a dead socket, and leaves non-socket paths alone. `shutdown` unlinks
  only the socket it created.
- `DaemonStore` implements the full protocol, including `build`; server-side
  `register_paths` is rejected. `Substituter` restores through
  `Store.import_nar`, so substitution also works through the daemon: the
  client verifies signatures and hashes and uploads the NAR, and the server
  validates and registers it.
- `PackagePlan(fetch_origins=False)` computes derivations without fetching
  sources. `sods install` and `upgrade` use it, try substitutes first, and call
  `materialize_origins(package)` only when a build is actually needed; other
  `PackagePlan` callers keep eager origin fetching.
- `Store.export_nar`/`import_nar` preserve input-addressed store paths, unlike
  `add_nar_to_store`, which derives a source path. `sods copy --from-socket`
  copies reference closures, dependencies first, and requires matching store
  directories.
- `sods builder --stdio` serves the protocol over stdio; `CommandStore` drives
  a child such as `ssh host sods builder --stdio`. An optional TLS listener
  uses a pre-shared token over the same JSON frames.

---

## Profiles and substitutes

- A profile generation is a store object: `manifest.json` plus a symlink farm.
  `add_path_to_store` scans symlinks and manifest, so generations reference
  packages and NAR-hash correctly.
- Generation links hold absolute store paths; the profile symlink holds the
  relative generation-link name. Switching creates a temp symlink and uses
  `os.replace`. `generations()` infers each store directory from its target.
- Every generation link is a GC root. `remove` creates a new generation without
  rebuilding; `gc` uses profile generations, `gcroots/`, and `result` links.
- Profile symlink farms merge top-level directories (`bin`, `share`, `lib`, …)
  with first-package-wins collisions. A file symlink shadows a later directory;
  an unmergeable non-directory raises `ProfileError`.
- `ProfileManager.gc_roots` uses `self.state_dir / 'gcroots'`, not the process
  default. `sods gc --all` removes generation links and the profile symlink
  before collecting.
- `delete-generations` removes explicit numbers or keeps the current plus the
  last N with `--keep N`; it refuses to delete the current generation and leaves
  store objects to GC.
- `sods shell` prepends the current profile's `bin`/`share`/`lib` to host search
  paths rather than hiding the host toolchain. `sods repl` injects `sods` and
  `PACKAGES`.
- Ed25519 uses pure-Python RFC 8032; non-canonical point encodings are rejected.
  It protects cache metadata, not local secrets.
- `NarInfo` has `FileHash` (compressed file) and `NarHash` (uncompressed NAR).
  The signature fingerprint is
  `1;<store-path>;<nar-hash>;<nar-size>;<comma-separated-refs>`.
- `LocalBinaryCache.add(..., compression='xz')` writes xz NARs and records
  `FileHash`/`FileSize`; default remains uncompressed. `Substituter` verifies
  signatures, references, file/NAR hashes, and drops a narinfo `deriver` when
  its `.drv` is absent from the target store.
- Substitutes require a trusted public key by default; `allow_unsigned=True` is
  explicit. Reference cycles are rejected; signature failures are not swallowed
  by multi-cache fallback.
- `sods cache keygen` writes a `0600` hex seed and `name:base64` public key;
  `sods cache add` publishes signed narinfos/NARs. `install`/`upgrade` accept
  `--substitute-url`/`--public-key`/`--allow-unsigned`; a missing substitute
  falls back to building, while a signature failure aborts.

---

## Python

- **`Map` keys** are restricted to `str`, `int`, `bytes`, `StorePath`, and
  `Hash`; `(type-name, str(key))` gives a total order. `Text` and floats are
  rejected.
- **Canonical records serialize only `compare=True` fields.** A class-level
  `canonical_name` overrides the qualified name; locally defined classes are
  rejected because `<locals>` is unstable.
- `Text.fmt(template, ...)` uses the template as the complete result; the
  receiver contributes only context. Use `receiver / template` for a prefix.
- Renaming a read-only directory fails with `EACCES`; stage writable, rename,
  then make read-only. `mv` of a `0555` directory also fails.
- `argparse` parent parsers can silently reset options shared with nested
  subcommands. Keep shared options on the outer parser or use distinct
  destinations.
- Pytest needs `--import-mode=importlib` because multiple `test_nar.py` files
  collide under default import mode.
- **f-strings discard `str` subclasses** (`BUILD_STRING` returns exact `str`).
  `Text.__format__` therefore raises; use `/`, `+`, or `Text.fmt()`.
- `string.Formatter` in Python 3.15 always calls `convert_field`, even for no
  conversion; return the value unchanged for `None`. `format_field` receives the
  object, so keep `int` intact for numeric specs.
- `dataclass_transform(frozen_default=True)` is required for basedpyright to
  understand `@record`.
- `dataclasses.fields()` needs a `DataclassInstance`/cast for generic objects
  (as in `canon.py`).
- `PYTHONHASHSEED` changes set order; canonical serialisation must sort. `id()`
  and `hash()` must never reach a derivation; floats are forbidden in canonical
  form.

---

## Tooling

- `blackest` installs a `black` executable; pre-commit runs `.venv/bin/black --check`.
- basedpyright uses `standard` mode with `extraPaths = ["src"]` and includes
  `src`, `tests`, and `tools`. import-linter forbidden contracts fail if the
  forbidden module is missing, so stub packages exist.
- Pre-commit runs black, basedpyright, import-linter, and the offline pytest
  suite. Network tests use external mirrors and `https://cache.sods.dev/`.

---

## Core hardening

- `collect_garbage([])` raises unless `collect_all=True`; the CLI store GC
  requires `--root` or `--all`.
- The store database has `Config(store_dir=…)` binding; opening the same DB
  against another store raises `StoreError`. A custom `--store-dir` without
  `--db` creates a fresh DB bound to that store; switching back fails clearly.
- `NarDirectory` sorts entries by raw name bytes and rejects duplicate names.
  Parsing an unsorted archive and dumping it yields canonical NAR bytes.
- Doctests in core modules run in the normal suite (`tests/test_doctests.py`).
- `StorePath` has no interning table; equality is structural.
- `sods hash` reports the full `OSError` rather than `error.strerror` (which can
  be `None`).

---

## Repository conventions

- `LocalStore` creates its store root in `__init__`. SQLite foreign keys are
  enabled per connection; `Refs` cascade on deletion.
- Store objects are read-only; deletion goes through `make_writable` and
  `shutil.rmtree`.
- `add_text_to_store` trusts explicit references; `add_path_to_store` scans and
  re-checks references by default.
- `sods store` options (`--store-dir`, `--db`) go before nested commands, e.g.
  `sods store --store-dir X --db Y add PATH`.
