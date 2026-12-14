# SODS

**SOftware Distribution System.** A portable package manager with a
content-addressed store, pure package definitions, hermetic bubblewrap builds,
profiles and generations, and signed binary substitutes.

The design law is:

> Evaluation is pure; execution is a separate program.

Package code builds values. Only the build engine performs effects.

## Status

The initial portable store is implemented and verified:

- **Store**: `/sods/store` (ZFS dataset `pool1/DATA/sods/store`), state in
  `/sods/state`.
- **Base packages**: the 13-package `stage4-base` set — bash, coreutils, gawk,
  grep, gzip, openssl, perl, pkgconf, python, sed, tar, xz, zstd — built
  against the self-hosted `glibc-2.41-stage4`.
- **Seed-free runtime**: the base closure is 14 nodes (13 packages plus
  stage-4 glibc) with no bootstrap or stage-2 references.
- **Self-hosted toolchain**: stage-3 GCC is built by stage-2 GCC; stage-4
  glibc is built by stage-3 GCC. Both rebuild reproducibly with `--check`.
- **Profiles**: `default` profile generation 1 contains `stage4-base` and runs
  bash, coreutils, sed, Python, and OpenSSL under bubblewrap with only the
  store and profile mounted.
- **Signed cache**: narinfo/NAR caches with Ed25519 signatures and xz
  compression can be served over HTTP/HTTPS and substituted into an empty
  store. A local Caddy endpoint serves the full 14-node closure at
  `https://cache.sods.test/` with an internal CA.
- **CI**: host-matrix tests on Debian, Fedora, and Arch, a signed-cache
  round-trip, and a clean-room self-hosting build run on GitHub Actions.

Architecture lives in `DESIGN.md`, current work in `ROADMAP.md`, and
hard-won implementation notes in `MEMORY.md`.

## Quick start

```sh
poetry install
poetry run pytest
poetry run sods version
```

### Build the self-hosted store

```sh
python tools/build_selfhosted.py \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --log-dir /sods/state/log/selfhost \
  --verify-closure

python tools/build_stage4_base.py \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --log-dir /sods/state/log/base \
  --verify-closure
```

`--check` on either tool rebuilds and compares registered NAR hashes.

### Install and use the stage-4 base

```sh
sods install \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --state-dir /sods/state \
  --profile default \
  stage4-base

sods list-generations --state-dir /sods/state --profile default
sods store --store-dir /sods/store --db /sods/state/db/db.sqlite verify
```

### Publish or consume a signed cache

```sh
sods cache keygen --secret cache.key --public cache.pub --name sods-cache-1
sods cache add --store-dir /sods/store --db /sods/state/db/db.sqlite \
  --cache /srv/sods-cache --key cache.key /sods/store/PATH
sods cache serve --cache /srv/sods-cache --listen 127.0.0.1:8080

sods substitute --store-dir /sods/store --db /tmp/target.sqlite \
  --url https://cache.example/sods/ \
  --public-key 'sods-cache-1:<base64>' \
  /sods/store/PATH
```

`tools/publish_stage4_cache.py --base-set` exports and signs the complete
stage-4 closure with xz-compressed NARs. For the local Caddy deployment, see
`MEMORY.md` and `/etc/caddy/Caddyfile`.

### Store and cache tools

```sh
sods store --store-dir /tmp/store --db /tmp/store.sqlite add ./directory
sods store --store-dir /tmp/store --db /tmp/store.sqlite verify
sods build ./some.drv
sods build --check bash-stage4
sods describe stage4-base
sods roll-back --state-dir /sods/state --profile default
sods gc --state-dir /sods/state --profile default
```

## License

SODS is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version. See
`LICENSE`.
