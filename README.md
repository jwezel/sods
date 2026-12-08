# SODS

**SOftware Distribution System.** A Guix-shaped derivation system implemented in
Python: pure package definitions, content-addressed store paths, hermetic builds,
profiles and generations.

SODS keeps Guix's top-level architecture — one language, records all the way
down, a store at the bottom — and Nix's mechanics: a pure evaluator, canonical
derivation hashes, a content-addressed store, sandboxed builds, and binary
substitutes.

The design law is:

> Evaluation is pure; execution is a separate program.

Package code builds values. Only the build engine performs effects.

## Status

Milestone **M2**: core values, Nix-compatible store paths, byte-exact NAR
archives, a content-addressed store with references/closure/GC, and pure
derivations with hash-modulo, canonical `.drv` I/O, and C0 source conformance
for `hello`, `zlib`, `sqlite`, and `python-attrs`.

## Quick start

```sh
poetry install
poetry run pytest
poetry run pytest -m network       # real Guix/Nix oracles
poetry run sods version
poetry run sods hash /path/to/tarball

poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db \
  add ./some-directory
poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db verify

poetry run sods drv show ./some.drv
poetry run sods drv path ./some.drv
```

`docs` live at the repository root: `DESIGN.md`, `ROADMAP.md`, `MEMORY.md`.
