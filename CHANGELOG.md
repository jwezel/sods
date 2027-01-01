# Changelog

All notable changes to SODS are documented in this file.

The project follows [Semantic Versioning](https://semver.org/) and the format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). While the
major version is zero, minor releases may contain breaking changes and patch
releases are reserved for compatible fixes.

## [Unreleased]

## [0.3.1] - 2027-01-01

### Fixed

- The Nix importer resolves the Nixpkgs cmake recipe variables `cmakeDir` and
  `cmakeBuildDir` into the package `source_root`, so CMake recipes that keep
  `CMakeLists.txt` in a subdirectory (for example `lz4`) configure and build
  instead of failing with a missing `CMakeLists.txt`.
- Built-in local patch origins now resolve in the installed wheel layout
  (`sods/pkgs/patches/...` inside site-packages) when `sods` is installed from
  a wheel or pipx. Previously they only resolved via the repository root, so
  running `sods install bash` outside a source checkout failed with
  `readline82-001: cannot read source`.

## [0.3.0] - 2027-01-01

### Added

- `@INPUT:<name>@` placeholders in package flags (`configure_flags`,
  `make_flags`, `install_flags`) and phase scripts expand to the planned store
  path of an input, using the names `$SODS_INPUTS` exposes; `@OUT@` remains the
  package output.
- Nixpkgs package importer (`sods.importers.nix`) and batch import tool
  (`tools/nix_import.py`) that converts Nixpkgs attributes into SODS package
  modules; generated output lives in the separate `jwezel/sods-packages`
  repository. The importer maps `installFlags` and the Nixpkgs license `free`
  flag into package metadata.
- Resumable all-Nixpkgs import worker (`tools/nix_import_all.py`) and
  systemd unit (`contrib/systemd/sods-nix-import.service`) that
  commits converted packages and queue entries in batches until every
  enumerated Nixpkgs attribute has an outcome.
- Incremental public-store catch-up builder
  (`tools/catch_up_public_store.py`) with systemd service/timer:
  builds license-compatible imported packages into `/sods/store`, signs and
  publishes closures, publishes corresponding sources, and records per-package
  state and failure cooldowns.
- Public-store license and source gates: dependency manifest entries are not
  root candidates; unfree/proprietary/unknown-license roots and dependencies
  are excluded; source collisions use hash-prefixed filenames; closure sources
  are merged into `SOURCES.json`.
- `[project.urls]` metadata for PyPI, plus `sods-packages` license metadata.

### Changed

- Generated Nix packages, manifest, and triage queue now live in the separate
  `jwezel/sods-packages` repository; `sods` discovers them via the
  `sods.package_sets` entry-point group.
- `tools/nix_import.py` and `tools/nix_import_all.py` accept `--output-repo`.
- The public cache is served only from the build-host origin; no other host
  stores a cache mirror or failover copy.
- Security and release documentation describe the public-store signing boundary
  and PyPI publication step.

### Removed

- `.github/workflows/nix-import.yml`, superseded by the package-set import
  worker that
  writes to `jwezel/sods-packages`.
- The public-cache mirror and Caddy failover configuration on secondary hosts.

## [0.2.0] - 2026-12-21

### Added

- End-user installation from release wheels or `pip install git+…`, plus
  `sods init` (canonical or `--rootless`), configuration files, and
  `sods doctor` prerequisite checks.
- Built-in default public substituter (`https://cache.sods.dev/`) and pinned
  key, with `--no-substitute` and TOML configuration overrides.
- Binary-cache installs no longer fetch package sources when every output is
  substituted; source materialization is deferred until a build is needed.
- Substitution works through the daemon by importing verified NARs.
- Example systemd units for system and per-user daemons in `contrib/systemd/`.
- Published corresponding source archives and patches for the stage-4 closure
  at `https://cache.sods.dev/sources/` with a `SOURCES.json` manifest.
- Published client-format `trusted-public-keys` alongside the raw public key.
- `tools/publish_sources.py` and tests for packaging cache sources.
- Automatic failover to a replicated cache mirror, plus scheduled verification
  that opens an issue when the public cache check fails.

### Removed

- Obsolete manual `cache-publish` and `cache-consume` workflows that pushed
  random-key caches to a `signed-cache` branch.

## [0.1.0] - 2026-12-21

### Added

- Pure Python evaluation of package definitions, canonical values, `.drv`
  derivations, and Nix-compatible store-path hashing.
- Content-addressed SQLite store with references, closure queries, read-only
  objects, verification, and garbage collection.
- Bubblewrap build engine with deterministic sandboxes, build logs, `--check`
  reproducibility verification, and an explicit impure host bridge.
- Profiles, manifests, generations, rollback, and `sods shell`.
- Ed25519-signed narinfo substitutes with xz-compressed NARs and recursive
  reference fetching.
- Single-user and multi-user daemon operation, TLS transport, and remote
  builder protocol.
- Self-hosted stage-4 base closure: bash, coreutils, gawk, grep, gzip, openssl,
  perl, pkgconf, python, sed, tar, xz, and zstd on glibc 2.41.
- Public signed substitute repository at `https://cache.sods.dev/` using key
  `sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ=`.
- Network test verifying the public repository's signatures and payload hashes,
  and a scheduled CI job that checks it daily.

[Unreleased]: https://github.com/jwezel/sods/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/jwezel/sods/releases/tag/v0.3.1
[0.3.0]: https://github.com/jwezel/sods/releases/tag/v0.3.0
[0.2.0]: https://github.com/jwezel/sods/releases/tag/v0.2.0
[0.1.0]: https://github.com/jwezel/sods/releases/tag/v0.1.0
