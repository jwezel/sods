# SODS — Roadmap

Architecture lives in `DESIGN.md`. This file is the development plan: what is
next, what is deliberately deferred, and what "done" means for each milestone.

## Conventions

- Each milestone has an **exit criterion** that is a test, not a feeling.
- A milestone is not expanded into a new phase until the previous exit passes.
- Anything postponed goes into "Open paths", with the reason.
- Package conversions carry conformance levels C0–C4 (see `DESIGN.md` §14).

---

## M0 — Core values and hashing

**Status: complete.**

- [x] Nix base32, canonical-bit validation, known vectors, hypothesis round-trip
- [x] `Hash` (hex/base32/SRI), XOR-fold compression
- [x] store paths: `text`, `source`, `output:<name>`, flat fixed output
- [x] canonical s-expression writer
- [x] `Text` with context; `Map`; `Lazy`; `record`
- [x] `sods hash` CLI
- [x] core purity audit (subprocess with an audit hook)
- [x] import-linter contract
- [x] external oracle: `cache.nixos.org` narinfo test

**Exit:** 58 tests pass; basedpyright clean; the Nix cache path is reproduced
exactly.

---

## M1 — The store

**Status: complete.**

- [x] NAR writer/reader, deterministic, round-trip tests
- [x] SQLite schema and migrations (`ValidPaths`, `Refs`,
      `DerivationOutputs`, `Realisations`, `SchemaVersion`, `Config`)
- [x] `add_text_to_store`, `add_path_to_store` (flat and recursive)
- [x] reference scanning over raw bytes and symlink targets
- [x] closure query; `verify`
- [x] GC: mark from roots, sweep, delete rows transactionally; empty roots are
      refused unless `collect_all`/`--all` is explicit
- [x] database bound to its store directory via `Config`
- [x] `NarDirectory` canonicalises entries and rejects duplicates
- [x] `sods store add / add-text / query / paths / verify / gc`
- [x] `LocalStore` behind the `Store` protocol
- [ ] `repair` (deferred to M5, when substitutes make it meaningful)

**Exit met:** a directory containing a stored path's hash part is scanned and
registered as a reference; closure is correct; GC keeps the closure of a root
and removes read-only trees; `verify` catches a tampered file; the NAR writer is
byte-identical to the NAR served by `cache.nixos.org`.

**Notes:** tests use a temp store directory and temp database. `/sods/store` is
only needed for end-to-end runs. `add_text_to_store` trusts explicit references;
`add_path_to_store` scans by default.

---

## M2 — Derivations and C0 fixtures

**Status: complete (C1 deferred to M4).**

- [x] `Derivation` and `Output` (input-addressed and fixed)
- [x] output path derivation for `out` and named outputs
- [x] derivation hashing, including the fixed-output blanking rule, canonical
      input ordering by hash, and output ordering by name
- [x] `allowed_references` validated against inputs and included in `.drv`
      references
- [x] canonical `.drv` write/read, round-trip, stable bytes
- [x] context coverage check: every `Text` reference appears in the inputs
- [x] `sods drv show / path / hash`
- [x] `tools/guix_snapshot.py`: pinned Codeberg fetch → `.scm` snapshots
- [x] C0 source fixtures for `hello`, `zlib`, `sqlite`, `python-attrs`
- [x] C0 network tests against the real upstream sources
- [ ] `tools/convert.py` and the C1 checker (moved to M4)
- [ ] pinned copy of Guix's `gnu-build-system.scm` phase list (M4)

**Exit met:** the four packages pass C0 without building anything; the same
derivation built by two code paths has one hash and one set of paths; the hash
is independent of the store directory; input derivation paths are replaced by
hashes.

---

## M3 — Build engine

**Status: complete.**

- [x] `BwrapSandbox`; `NullSandbox` refuses rather than faking a sandbox
- [x] build root assembly, `/proc` and `/dev`, clean environment
- [x] log capture, `SOURCE_DATE_EPOCH`, `TZ`, `LC_ALL`, umask
- [x] output registration, reference scan, `allowed_references`
- [x] `--check` rebuild and NAR-hash comparison
- [x] host-toolchain bridge: `impure_host_toolchain`, `substitutable=False`
- [x] `sods build FILE.drv`
- [x] full GNU hello build and run in the network test

**Exit met:** GNU hello builds and runs under bubblewrap; `--check` produces the
same NAR; an impure derivation marked substitutable is rejected.

**Notes:** the host bridge is temporary. It exposes the host root read-only and
must never be exportable or substitutable. The deterministic sandbox workdir
`/mnt` is required for reproducible debug info. File outputs and a minimal
input-only root are M6.

---

## M4 — Language layer and first conversions

**Status: complete (partial).**

- [x] `package`, `origin`, `package_scope`
- [x] build systems: `trivial`, `copy`, `gnu`, `pyproject`, `cmake`
- [x] phase algebra: `replace`, `before`, `after`, `delete`, `skip`
- [x] step values: `Shell`, `Run`, `Copy` (`Substitute`, `PatchShebang`,
      `Mkdir`, `Chdir` deferred)
- [x] `override`, `override_attrs`, `call_package`
- [ ] `fix` / `rec_scope` (deferred)
- [x] AST purity policy for `sods/pkgs/packages`
- [x] hash-seed sweep over the package set
- [x] `tools/convert.py`: Guix fixture → Python skeleton
- [x] phase-name/flag C1 contract against the pinned Guix `%standard-phases`
      list (ordered subset; full parity deferred)
- [x] `hello`, `zlib`, `sqlite` pass C0–C3s
- [ ] `python-attrs` C3s (needs a host Python with pip/build backends; C0/C1
      pass)
- [ ] `sods verify <package>` (deferred)
- [x] `sods build hello`

**Exit met for the host-toolchain packages:** the three C-level packages build,
run, and `--check`; the purity gate and hash-seed sweep pass.  Full package
manager UX and `sods verify` move to M5.

---

## M5 — Profiles, substitutes, and CLI

**Status: complete (partial).**

- [x] profile generations, atomic switch, rollback
- [x] manifests and transactions
- [x] `install`, `remove`, `upgrade`, `list-generations`, `roll-back`
- [x] `sods shell` and `sods repl`
- [x] GC roots from profiles and `result` links
- [x] `sods gc`, `sods size`, `sods graph`
- [x] narinfo parsing, ed25519 signatures, local binary cache
- [x] cache key generation and signed publishing (`sods cache keygen/add`)
- [x] `sods substitute`
- [x] `--substitute-urls` integration into `install`
- [x] `sods describe`
- [x] `sods repl`
- [x] recursive substitute dependency fetching
- [x] generation deletion policy (`delete-generations`)

**Exit met:** install → upgrade → rollback → gc works through the CLI with a
real GNU hello build, and a signed local cache round-trips through
`sods substitute`.

---

## M6 — Daemon, bootstrap, system

**Status: partial.**

- [x] `sods daemon`: unix socket, peer credentials, socket groups, threaded requests, server-side builds
- [x] client authentication; build users and group; multi-user permissions
- [x] `DaemonStore`
- [x] `--daemon`/`--daemon-socket` on build, store, package-manager, and system commands
- [x] bootstrap seed manifest/verifier and hex0/hex1 stage0/stage1 artifacts
- [x] self-hosting hex1 assembler in the seed
- [x] hex2 assembler (built by hex1) and hex2 stage2
- [x] hex3 assembler (built by hex2) and hex3 stage3
- [x] hex4 assembler (built by hex3) and hex4 stage4
- [x] hex5 assembler (built by hex4) and hex5 stage5
- [x] hex6 assembler (built by hex5) and hex6 stage6
- [x] hex7 assembler (built by hex6) and hex7 stage7
- [x] hex8 assembler (built by hex7) and hex8 stage8
- [x] hex9 assembler (built by hex8) and hex9 stage9
- [x] hex10 assembler (built by hex9) and hex10 stage10
- [x] hex11 object format, assembler, linker, and stage11
- [x] hex12 compiler for a small imperative language
- [x] hex13 compiler with comparisons and if/while control flow
- [x] hex14 compiler with functions, stack frames, and call/ret
- [x] hex15 compiler with strings, byte arrays, indexing, and puts
- [x] hex16 compiler with typed pointers, word arrays, and scaled access
- [x] hex17 compiler with typed signatures, structs, and field access
- [x] hex18 compiler with nested structs and arrays of structs
- [x] hex19 compiler with a bump allocator and dynamic buffers
- [x] hex20 compiler with block scoping and a free-list allocator
- [x] hex21 compiler with block splitting/coalescing and pointer equality
- [x] hex22 compiler with function-pointer types and indirect calls
- [x] hex23 compiler with a built-in standard library
- [x] hex24 compiler with printf-style formatting and buffered writes
- [x] hex25 compiler with include composition and global constants
- [x] hex26 compiler with global mutable state
- [x] hex27 compiler read builtin and self-hosted tokenizer
- [x] hex28 compiler prototypes and self-hosted AST parser
- [x] hex29 compiler division/modulo and self-hosted code generator
- [x] hex30 compiler limits and self-hosted function/frame/call codegen
- [x] hex31 self-hosted comparisons, if/else, and while codegen
- [x] hex32 self-hosted strings, data buffers, and indexing
- [x] hex33 self-hosted heap allocation and pointer arithmetic
- [x] hex34 self-hosted structs and field access
- [x] hex35 self-hosted constants, globals, and dynamic fixups
- [x] hex36 self-hosted forward declarations and large frames
- [x] hex37 self-hosted bytes/strlen/read builtins and fixed point
- [x] hex38 self-hosted write builtin and image assembler
- [x] hex39 self-hosted standard library and source-to-binary driver
- [x] hex40 self-hosted logical/unary operators and function pointers
- [x] hex41 self-hosted includes and larger struct/field tables
- [x] hex42 self-hosted typed/nested structs and for/switch control flow
- [x] hex43 self-hosted continue, do/while, enums, and unions
- [x] hex44 self-hosted bitwise operators and typedef
- [x] hex45 self-hosted goto/labels and sizeof
- [x] hex46 self-hosted struct pointers and struct arrays
- [x] hex47 self-hosted sized integers and casts
- [x] hex48 self-hosted typed globals and static/extern linkage
- [x] hex49 self-hosted fixed-size arrays and const globals
- [x] hex50 self-hosted array initializers and 2D arrays
- [x] hex51 self-hosted scalar pointers, dereference, and array decay
- [x] hex52 self-hosted variadic functions and va_arg
- [ ] hex53 → … → gcc/Python chain, drop the host bridge
- [x] NAR export/import and `sods copy` daemon-to-store transport
- [x] remote builders over SSH stdio (`sods builder --stdio`, `CommandStore`)
- [ ] optional native authenticated TCP/TLS listener
- [x] PyPI importer: `sods import pypi PROJECT [--version V] [--json]`
- [x] crates.io, git, and Hackage importers
- [x] `sods.system`: operating-system record and services
- [ ] bootable system image (kernel, initrd, bootloader, service manager)
- [ ] broader Guix conversion set; C4 measurements
- [x] Linux-only sandbox documented; macOS deferred

**Partial exit:** a local client can use the daemon through the full `Store`
protocol, peers are authenticated, builds run in the daemon (optionally as
build users), and an `OperatingSystem` value materialises a configuration store
object.  The hex53 → gcc/Python chain, a bootable image, and C4 remain.

---

## Open paths

- **Content-addressed derivations** (floating CA). Deferred: the hash-modulo
  and realisation model must be right first. The `Output` sum already has room.
- **Derivation JSON.** Implemented as `sods drv show --json`; the canonical
  text remains the hash contract.
- **Remote builders.** SSH stdio is implemented (`sods builder --stdio`,
  `CommandStore`, `--builder-command`, `--from-command`); a native
  authenticated TCP/TLS listener is optional future work.
- **Binary cache signing key management.** Implemented as `sods cache keygen`
  and `sods cache add`; key distribution to clients is manual.
- **`sods import guix`.** Full Scheme parsing is out of scope; the snapshot tool
  only extracts the fields needed for C0/C1.
- **Reproducible Python bytecode.** Not needed for derivations; note it if
  `pyproject-build-system` ever ships `.pyc` files.
- **Cross-compilation.** `system` is a field from M2; the build environment and
  `--target` handling are M6+.
- **Windows/macOS sandbox.** Requires a different sandbox backend, not just a
  flag.
- **Performance.** Package-set evaluation speed is not a bottleneck yet; profile
  before optimising.

---

## Remaining blockers

The repository is green and the local, multi-user, importer, profile, substitute,
and daemon milestones are implemented.  The remaining M6 items need resources
this environment does not provide:

- **Bootstrap chain:** the seed manifest, verifier, hex0–hex11 stages, a
  freestanding object linker, the hex12–hex30 compilers, self-hosted
  tokenizer/parser/forward-codegen components, and self-hosting assemblers
  exist; the self-hosted generator, assembler, and driver reproduce
  themselves, and hex53 → … → gcc/Python and dropping the host bridge
  remain.
- **Bootable image:** needs a kernel, initrd, bootloader, and root/VM testing.
- **C4 measurements:** need a Guix installation to compare against.

These are separate infrastructure projects, not local code changes.

---

## Immediate next actions

1. Continue from the self-hosting hex52 driver to hex53 → … → gcc/Python,
   then remove the host bridge.
2. The remaining conversion-fidelity gaps and broader Guix C4 measurements.
3. Bootable system image: kernel, initrd, bootloader, service manager.
