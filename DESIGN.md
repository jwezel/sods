# SODS — Design

**SOftware Distribution System.** A portable package manager with a
content-addressed store, pure package definitions, hermetic builds, profiles
and generations, and signed binary substitutes.

The design law is:

> **Evaluation is pure; execution is a separate program.**

Package definitions are values built by ordinary Python functions. The planner
turns them into derivations; the build engine is the only layer that performs
effects. The store is the memo table for that pure evaluation.

SODS uses Nix-compatible store paths, canonical NAR serialization, Ed25519
narinfos, and signed substitutes for its interoperable metadata layer. Its Python
evaluator, planner, build engine, package set, and release criteria form a
SODS-native distribution toolchain.

---

## 1. Layering

```
sods.core      values, base32, hashing, store paths, canonical form, errors
sods.store     SQLite metadata, NAR, references, closure, GC
sods.drv       Derivation, outputs, hash-modulo, .drv I/O
sods.engine    store protocol, build runner, sandbox
sods.daemon    unix-socket/TLS store service, remote builder transport
sods.lang      purity gates, package planning, phases, steps
sods.pkgs      package records, origins, build systems, the package set
sods.profile   manifests, generations, transactions, rollback
sods.subst     narinfo, Ed25519 signatures, local/HTTP/HTTPS caches
sods.cli       the `sods` command
```

`core` is a leaf and may not import other SODS packages; `import-linter`
enforces the layer contracts in pre-commit. The CLI remains stdlib-only and
must run before any package has been built.

---

## 2. Values and canonical form

Records are frozen, slotted dataclasses with structural equality and hashing.
`Map` is an immutable mapping ordered by `(type_name, str(key))`; its permitted
keys are `str`, `int`, `bytes`, `StorePath`, and `Hash`. `Text` is excluded
because two texts with the same characters can carry different store
references.

`Text` carries a set of referenced store paths (its context). Addition and `/`
preserve and union context; `Text.fmt()` interpolates named arguments as the
complete result; `Text.__format__` raises so Python f-strings cannot silently
drop provenance. Every reference in a derivation must be covered by
`input_drvs` or `input_srcs`.

Hashes are taken over a canonical s-expression encoding: sorted map keys,
sorted records, no floats, no timestamps, host names, PIDs, or object
addresses. The canonical writer covers scalars, byte strings, lists, maps,
hashes, and records; record fields excluded from equality are excluded from
hashes. `PYTHONHASHSEED` sweeps verify package-set stability.

---

## 3. Store paths and hashing

### Base32 and `Hash`

Store paths use Nix base32 (`0123456789abcdfghijklmnpqrsvwxyz`, 5 bits per
character, most-significant group printed last). Decoding rejects non-canonical
trailing bits. `Hash` keeps full digests (SHA-256 is 32 bytes) with hex, Nix
base32, and SRI renderings; store-path hash parts are separately produced by
XOR-folding a SHA-256 digest to 20 bytes.

### Store-path recipe

```
source = type + ":" + "sha256:<hex>" + ":" + store_dir + ":" + name
hash_part = base32(xor_fold(sha256(source), 20))
path = store_dir + "/" + hash_part + "-" + name
```

Type strings follow Nix conventions: `text` with reference annotations,
`source` for recursive fixed outputs, `output:<name>` for input-addressed
outputs, and fixed-output type strings for flat and recursive content hashes.
The store directory is part of every hash, making `/sods/store` the canonical
production root. Tests can exercise another store root explicitly and validate
the result against captured Nix cache metadata.

### NAR and SQLite metadata

The NAR writer emits canonical entries (sorted directory names, 8-byte
little-endian length prefixes, optional executable marker, symlink targets).
The SQLite store records valid paths, references, derivers, output mappings,
and schema/config state. Every database is bound to its store directory.

`LocalStore` scans file contents and symlink targets for candidate store hash
parts to discover references. It supports adding text, flat files, recursive
trees, and NARs; registering build outputs; verifying contents and derivers;
computing closures; and mark-and-sweep GC from profile and explicit roots.
`add_path_to_store` validates references after staging; fixed and copied
outputs reject self-references, while input-addressed build outputs may
reference themselves.

---

## 4. Derivations

`Derivation` contains name, system, builder, args, environment, input
derivations/sources, outputs, and policy fields. Input-addressed outputs have
paths derived from the derivation hash; fixed outputs take their path from the
declared content hash.

The derivation hash is computed from a canonical **hash form**. The hash form
blanks input-addressed output paths, replaces input derivations with their own
hashes, retains fixed-output content addresses, preserves argument order, and
sorts input entries by hash key followed by requested output names. Policy
fields remain in the full `.drv` form while selecting the output path.

`.drv` files use canonical s-expressions for deterministic bytes and
round-trip through `DerivationGraph`. The graph writes derivations through the
store and computes output paths. A parent's `.drv` references input `.drv`
paths; the engine ensures those files exist before rewriting a parent.

---

## 5. Build engine and sandbox

`BwrapSandbox` runs each build in a bubblewrap namespace with a clean
environment, deterministic working directory `/mnt`, deterministic
`SOURCE_DATE_EPOCH`, `TZ=UTC`, `LC_ALL=C`, and umask 022. The host bridge is
selected explicitly for impure packages and binds a restricted host root
read-only for local builds. `NullSandbox` provides a fail-closed alternative.

Outputs are staged under the store in `.sods-output-*` directories and bound
over placeholder output paths. After a successful build, references are scanned
and must be a subset of declared inputs and outputs; outputs are renamed into
place and registered atomically. Build logs are captured separately.

`BuildEngine.build` short-circuits when every output is already valid, except
when `--check` requests a rebuild and NAR-hash comparison. If a fast-path
derivation lacks its `.drv` in the store, the engine builds its inputs and
writes the `.drv`, keeping each parent’s reference set complete.

`--check` rebuilds in staging and compares NAR hashes and sizes without
changing the registered store.

---

## 6. Packages, origins, and phases

A `Package` value carries name, version, source(s), builder, inputs, native
inputs, build system, phases, environment, outputs, and policy flags. A package
with `impure_host_toolchain=False` must use a store builder such as a pure
`bash`; the planner derives `PATH` and `SODS_INPUTS` from inputs. Origins are
fixed outputs (`url-fetch`, `git-fetch`, or a local source) and are fetched
through `PackagePlan`, the effectful boundary of evaluation.

`BuildSystem` objects provide reusable phase lists. `gnu-build-system` implements
configure/build/install plus stripping, linker-cache creation, licence files,
documentation compression, and output handling; `trivial`, `copy`, `pyproject`,
`cmake`, `cargo`, and `haskell` systems cover other shapes. Phases are immutable
and support `replace`, `before`, `after`, `skip`, and deletion. Steps are `Shell`
scripts, `Run` commands, or `Copy` operations.

The AST purity policy keeps package modules declarative. It recognizes file
I/O, process spawning, randomness, time access, and direct store or engine effects
as effects for the planner to reject, leaving value construction as the package
definition’s role.

---

## 7. Profiles and generations

A profile is a sequence of immutable store objects. Each generation contains a
`manifest.json` plus a symlink farm over package outputs (top-level directories
are merged; the manifest is the source of truth). Generation links hold
absolute store paths while the profile symlink is switched atomically with
`os.replace`.

`install`, `remove`, `upgrade`, `roll-back`, `delete-generations`, and `gc`
operate on manifests and store roots. Every generation link is a GC root; `gc`
also considers explicit `gcroots/` and `result` links and refuses an empty root
set unless `--all` is explicit.

Stage-4 packages are registered under suffixed names (`bash-stage4`,
`coreutils-stage4`, …) and grouped as `BASE_SETS['stage4-base']`. Installing
`stage4-base` expands to 13 manifest entries; `describe` and `remove` understand
the group, and `upgrade` resolves the suffixed registry names.

---

## 8. Substitutes and binary caches

`NarInfo` models store path, URL, compression, uncompressed NAR hash/size,
file hash/size, references, deriver, CA field, and signatures. Ed25519 is
implemented in pure Python (RFC 8032 vectors; non-canonical point encodings are
rejected). The signed fingerprint is:

```
1;<store-path>;<nar-hash>;<nar-size>;<comma-separated-references>
```

`LocalBinaryCache` writes NARs (optionally xz-compressed) and signed narinfo
files. `Substituter` fetches narinfos, verifies store path and signatures,
fetches references recursively (rejecting cycles), downloads and verifies the
NAR/file hashes, and registers the restored tree. An unsigned cache requires an
explicit `--allow-unsigned`; the deriver recorded in a narinfo is retained when
its `.drv` is present in the target store and omitted when only the substituted
output is available.

`sods cache keygen`, `sods cache add`, and `sods cache serve` provide key
generation, publishing, and local HTTP serving. `tools/publish_stage4_cache.py`
builds a package or the whole `stage4-base` set, signs with a persistent key,
and exports xz-compressed cache content. The public repository serves that cache at
`https://cache.sods.dev/` (static files on starfish, reverse-proxied by Caddy
on remote1); the local development deployment serves it with Caddy's internal
TLS CA at `https://cache.sods.test/`. The layout is a static directory of
narinfos and `nar/*.nar.xz`, so any static HTTPS/CDN host can replace Caddy
without changing clients.

---

## 9. Self-hosted base

The bootstrap chain is a binary seed followed by source-built stages:

1. **Stage 0**: pinned Guix bootstrap binaries (bash/tar/xz/mkdir, static
   toolchain seeds). These are only inputs for the first source-built stages.
2. **Stage 2**: pure m4, bison, findutils, Linux 6.6 headers, glibc 2.41,
   full GCC 12.5, and binutils 2.42. A C++-enabled stage-2 GCC provides libstdc++
   and g++ for later compiler builds.
3. **Stage 3**: `gcc-12.5.0-stage3`, compiled by stage-2 GCC, with a stage-3
   sysroot and libstdc++/libgcc shipped in its own output. Its runtime closure
   is four nodes (stage-3 GCC, glibc 2.41, stage3-sysroot, sed) and is
   reproducible.
4. **Stage 4**: `glibc-2.41-stage4`, compiled by stage-3 GCC, with a
   single-node closure and reproducible rebuild.
5. **Stage-4 base**: the 13 pure base packages rebuilt with `cc-stage4` and
   `glibc-2.41-stage4`. Their runtime closure is the 14-node, self-contained
   stage-4 base; the packages are reproducible and run in a bubblewrap profile
   with only the store and profile mounted.

Reproducibility requires metadata hygiene: glibc ELF debug info is stripped;
bash's loadable-builtin sample makefile is removed; gzip/zstd wrappers use
`grep` from `PATH`; Python metadata is sanitized; Perl configuration metadata
and its linker wrapper are rewritten for the active store; GCC uses
`-frandom-seed=0` and a fixed PCH checksum. These steps are part of the design and establish the reproducible,
self-contained stage-4 closure.

The build helpers `tools/build_selfhosted.py` and `tools/build_stage4_base.py`
build these stages and verify closures. The populated production store is
`/sods/store` with state in `/sods/state`; paired ZFS snapshots preserve the
empty, toolchain, base, and profile points.

---

## 10. Daemon and remote builders

The daemon is a multi-user Unix-socket service with peer-credential checks,
optional group access, optional build users, threaded request handling, and a
locked store. `DaemonStore` implements the store protocol, including builds;
clients register derivations and receive results without writing the store
directly.

`export_nar`/`import_nar` preserve input-addressed store paths. `CommandStore`
speaks the same JSON-over-stdio protocol to a subprocess such as
`sods builder --stdio` over SSH; `sods build --builder-command` and `sods copy
--from-command` use it for remote builds and copies. An optional authenticated
TLS listener exposes the same protocol.

---

## 11. Purity and determinism

1. Layer contracts via `import-linter`.
2. AST policy rejecting I/O, subprocesses, sockets, time/random, floats, and
   unsafe builtins in package definitions.
3. Audit-hook tests denying file/network/process effects during pure
   evaluation.
4. `PYTHONHASHSEED` sweeps over the package set.
5. Hash-form canonicalisation, deterministic environment and build directory,
   and `--check` rebuild comparisons.

Sandboxing is Linux-only. The host-toolchain bridge is an explicit escape hatch
for local legacy packages and is never substitutable.

---

## 12. Tooling and status

- Packaging: Poetry; formatting: blackest (`black` executable); types:
  basedpyright standard mode; tests: pytest + hypothesis; layers:
  import-linter; hooks: pre-commit.
- Runtime dependencies: Python standard library only.

The core store, engine, language layer, profiles, substitutes, self-hosted
toolchain, stage-4 base, local store, Caddy HTTPS cache, and CI are working.
The suite reports 583 passing tests with network tests selected separately,
basedpyright is clean, and all import-linter contracts are kept.
