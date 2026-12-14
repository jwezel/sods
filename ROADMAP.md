# SODS — Roadmap

Architecture lives in `DESIGN.md`; implementation notes live in `MEMORY.md`.
This file is the current development plan for the portable package manager.

## Scope

SODS is a package manager, not an operating-system distribution. Its job is to
evaluate package definitions purely, build them hermetically into a
content-addressed store, manage profiles and generations, and distribute
signed binary substitutes.

Guix and Nix remain design influences for store-path math, derivation hashing,
profiles, and substitutes. Reproducing Guix derivations or byte-identical NARs
is not a release gate; the gates are SODS-native reproducibility, host
independence, and a seed-free self-hosted base.

## Verified baseline

### Core

- [x] Values, canonical form, Nix-compatible base32 and store-path hashing
- [x] SQLite store with references, closures, verification, GC, and read-only
      objects
- [x] Derivations, fixed outputs, canonical `.drv` files, and derivation graph
- [x] Bubblewrap build engine with deterministic `/mnt`, logs, staged outputs,
      `--check`, and the explicit impure host bridge
- [x] Pure package definitions, origins, build systems, phases, and planner
- [x] Profiles/manifests/generations, rollback, GC roots, `sods shell`
- [x] Signed substitutes, Ed25519 narinfos, xz compression, and recursive
      reference fetching
- [x] Single-user/multi-user daemon and NAR transport for remote builders

### Self-hosted base

- [x] Verified Guix bootstrap binaries as stage 0
- [x] Stage-2 toolchain: pure m4/bison/findutils, Linux 6.6 headers, glibc
      2.41, full GCC 12.5, and binutils 2.42
- [x] 13-package pure base (bash, coreutils, gawk, grep, gzip, openssl, perl,
      pkgconf, python, sed, tar, xz, zstd) with `--check` reproducibility
- [x] Pure-base runtime closure is 14 nodes (13 packages plus glibc) with
      no bootstrap or stage-2 references
- [x] Stage-3 GCC built by stage-2 GCC: 4-node seed-free closure
- [x] Stage-4 glibc built by stage-3 GCC: single-node closure
- [x] Stage-4 base set rebuilt with `cc-stage4`/`glibc-2.41-stage4`: 14 nodes,
      0 seed nodes; verified by binaries and a bwrap-only profile
- [x] `stage4-base` registry group expands to 13 suffixed manifest entries;
      `sods install stage4-base`, `describe`, and `remove` support it

### Store, cache, and CI

- [x] Local populated store `/sods/store` with state in `/sods/state`;
      `default` profile generation 1
- [x] Paired ZFS snapshots on `pool1/DATA/sods/{store,state}` for empty,
      toolchain, base, and profile stages
- [x] Local Caddy HTTPS cache at `https://cache.sods.test/` serving the full
      14-node signed xz closure from `/srv/sods-cache`
- [x] Signed-cache round-trip and real-closure consume checks on GitHub
      Actions; clean-room self-hosting build from an empty store
- [x] Host-matrix workflow green on Debian, Fedora, and Arch

## Immediate next actions

1. **Cache hosting beyond one machine.** Move `/srv/sods-cache` (or its
   successor) to object storage/CDN when the cache needs to serve other hosts
   or larger closures; GitHub raw has a 100 MB per-file limit.
2. **Snapshot retention.** Keep `@0-empty`, `@2-base`, and `@3-profile` as
   restore points; destroy `@1-toolchain` once no longer needed. Decide
   whether build-only seed/toolchain paths stay in the store or are collected
   after the profile is rooted.
3. **Package coverage.** Add the next package set on top of the stage-4 base
   (for example build tooling and libraries) with reproducibility checks and
   the same seed-free closure discipline.
4. **Expose stage-4 by default.** Point default-profile documentation and any
   package-set conveniences at `stage4-base`; keep the stage4 registry distinct
   from the host-toolchain package registry.
5. **Keep CI warm.** Populate the shared Actions store cache with a green
   selfhost/cache-publish run so re-verification does not rebuild from source.
