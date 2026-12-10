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

Milestone **M6 (partial)**: core values, a content-addressed store, pure
derivations, a bubblewrap engine, converted packages, profiles with rollback and
signed substitutes, a single-user store daemon with `DaemonStore`, and a
declarative `OperatingSystem` configuration value. The Guix bootstrap seed
and pure bootstrap packages are implemented; the gcc-4.9 → Python chain and
a bootable image remain.

## Quick start

```sh
poetry install
poetry run pre-commit install     # after poetry install; hooks use .venv tools
poetry run pytest
poetry run pytest -m network       # real Guix/Nix oracles
poetry run sods version
poetry run sods hash /path/to/tarball
poetry run sods import pypi attrs
poetry run sods import crates serde
poetry run sods import hackage aeson
poetry run sods cache keygen --secret /tmp/cache.key
poetry run sods bootstrap list
poetry run sods bootstrap fetch --store-dir /tmp/sods-store --db /tmp/sods.db
poetry run sods bootstrap verify --store-dir /tmp/sods-store --db /tmp/sods.db
poetry run sods bootstrap seed --output /tmp/sods-seed
poetry run sods bootstrap unpack --store-dir /tmp/sods-store --db /tmp/sods.db \
  --name bootstrap-binaries --output /tmp/binaries

# Assemble a bootable image (kernel image and rootfs tree are inputs):
# poetry run sods system image --kernel /sods/store/...-linux-6.6.30/boot/vmlinuz \
#   --rootfs /tmp/binaries --output /tmp/image

# C4 is available when Guix is installed:
# poetry run sods c4 compare --package hello --path /sods/store/...

poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db \
  add ./some-directory
poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db verify

poetry run sods drv show ./some.drv
poetry run sods drv path ./some.drv
poetry run sods build ./some.drv
poetry run sods build hello
poetry run sods build --check hello

poetry run sods install hello
poetry run sods install --substitute-url file:///tmp/cache --allow-unsigned hello
poetry run sods list-generations
poetry run sods roll-back
poetry run sods delete-generations --keep 2
poetry run sods gc
poetry run sods shell
poetry run sods repl

poetry run sods daemon          # leave running in one shell
poetry run sods build --daemon-socket ~/.local/var/sods/daemon-socket/socket hello
poetry run sods copy --from-socket ~/.local/var/sods/daemon-socket/socket /sods/store/PATH
poetry run sods build --builder-command "ssh host sods builder --stdio" hello
poetry run sods copy --from-command "ssh host sods builder --stdio" /sods/store/PATH
poetry run sods system build ./system.py
```

`docs` live at the repository root: `DESIGN.md`, `ROADMAP.md`, `MEMORY.md`.

## License

SODS is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version. See
`LICENSE`.
