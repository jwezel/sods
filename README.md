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

Milestone **M5**: core values, Nix-compatible store paths, byte-exact NAR
archives, a content-addressed store, pure derivations, a bubblewrap build
engine, a pure package layer with conversions, profile generations with
rollback and GC roots, and signed binary-cache substitutes.

## Quick start

```sh
poetry install
poetry run pre-commit install     # after poetry install; hooks use .venv tools
poetry run pytest
poetry run pytest -m network       # real Guix/Nix oracles
poetry run sods version
poetry run sods hash /path/to/tarball

poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db \
  add ./some-directory
poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db verify

poetry run sods drv show ./some.drv
poetry run sods drv path ./some.drv
poetry run sods build ./some.drv
poetry run sods build hello
poetry run sods build --check hello

poetry run sods install hello
poetry run sods list-generations
poetry run sods roll-back
poetry run sods gc
```

`docs` live at the repository root: `DESIGN.md`, `ROADMAP.md`, `MEMORY.md`.

## License

SODS is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version. See
`LICENSE`.
