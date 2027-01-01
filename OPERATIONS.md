# SODS substitute repository operations

## Public repository

The public signed substitute repository is:

**https://cache.sods.dev/**

It publishes the self-hosted `stage4-base` runtime closure (14 store paths) as
xz-compressed NARs with Ed25519-signed narinfos.

Signing key:

```text
sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ=
```

## Layout and HTTP behavior

The repository is a static directory:

* `/<hash-part>.narinfo` — signed narinfo for the store path with that hash part
* `/nar/<file-hash>.nar.xz` — compressed NAR payload referenced by a narinfo
* `/public.key` — raw 32-byte Ed25519 public key
* `/trusted-public-keys` — client-format `name:base64` public key line
* `/paths.json` — package names, output paths, and the published closure
* `/sources/<filename>` — corresponding source archives and patches
* `/sources/SOURCES.json` — source manifest with hashes, URLs, and store paths

It is served over HTTPS only, with:

* `GET` and `HEAD` allowed; `POST`, `PUT`, and `DELETE` return `405`
* `Cache-Control: public, max-age=31536000, immutable` on `/nar/*`
* `Cache-Control: public, max-age=3600` on `*.narinfo`, `/paths.json`,
  `/trusted-public-keys`, and `/sources/*`
* `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, and no
  `Server` header

## Consuming the repository

Substitute a single store path into `/sods/store` (store paths are bound to
that store directory):

```sh
poetry run sods substitute \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --url https://cache.sods.dev/ \
  --public-key "sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ=" \
  /sods/store/PATH
```

`install` and `upgrade` accept the same `--substitute-url` and `--public-key`
options. They use `https://cache.sods.dev/` and the pinned key above by
default; `--no-substitute` disables that.

Configuration is read from `$SODS_CONFIG` or
`$XDG_CONFIG_HOME/sods/config.toml` (`~/.config/sods/config.toml`):

```toml
store_dir = "/sods/store"
state_dir = "/sods/state"
substitute_urls = ["https://cache.sods.dev/"]
public_keys = ["sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ="]
```

CLI flags override configured URLs; an explicit `--substitute-url` without
`--allow-unsigned` still trusts the pinned public key unless `--public-key`
overrides it. `sods init --write-config` writes the store and state paths.

Verify the repository end to end:

```sh
poetry run pytest -m network tests/network/test_public_cache.py
```

The test pins the key above, verifies the baseline narinfo signature and NAR
hashes, checks `/paths.json`, `/trusted-public-keys`, `/sources/SOURCES.json`,
and confirms write methods are rejected. The scheduled `public-cache` workflow
runs it daily and opens or updates an issue if it fails.

## Corresponding sources

GPL/LGPL binaries distributed through the public cache must be accompanied by
their corresponding source. Publish them with:

```sh
poetry run python tools/publish_sources.py \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --cache-dir /srv/sods-cache
```

The builder also copies the corresponding source origins for each successfully
built package into `sources/` and merges them into `sources/SOURCES.json`
without overwriting the existing stage4 entries. This copies the source archives
and patches for the `stage4-base` packages and the stage-4 glibc into
`sources/` and writes `sources/SOURCES.json` with each package, origin name,
SHA-256, upstream URL(s), local patch path, and store path. Build scripts and
patches also live in this repository at the matching release tag.

## Public store catch-up

The public store is populated incrementally on `starfish` by
`tools/catch_up_public_store.py`, scheduled by
`contrib/systemd/sods-public-store.timer` every 8 hours. The builder reads the
imported package manifest from a clean `sods-packages` checkout under
`/home/j/sods-import/public/`, builds missing packages into the canonical
`/sods/store`, signs their closures with `sods-cache-1`, and writes missing
narinfos/NARs into `/srv/sods-cache` on starfish. State is kept in
`/home/j/sods-import/public/public-store-state.json`; build logs are under
`/home/j/sods-import/public/logs`.

The `sods-cache-1` secret key is on starfish at
`/home/j/.config/sods/cache.key` (mode `0600`, outside `/srv/sods-cache`)
because starfish is the signing/build host for this service. Keep an offline
backup; never copy it into the cache directory or repository.

`cache.sods.dev` is served from the starfish origin through the existing TLS
front end. Do not copy, mirror, or synchronize cache or store data to
`remote1`.

## Availability and replication

The public URL is served through a TLS front end from the starfish origin.
Health checks poll `/public.key`; an origin outage should be visible within a
few seconds. Do not mirror cache or store data to `remote1`; if an older
`/srv/sods-cache-mirror` exists there from prior operations, leave it
unmodified and retire it separately only with explicit approval.

## Publishing and verification

1. Build and sign a stage4 cache directory with
   `tools/publish_stage4_cache.py --base-set --secret-key … --key-name
   sods-cache-1` (this writes `public.key`, `trusted-public-keys`, narinfos,
   NARs, and `paths.json`).
2. Publish corresponding sources with `tools/publish_sources.py`.
3. Stage the directory on the serving host, verify it, then swap it into place
   atomically. Do not copy the cache to remote1.
4. Verify `https://cache.sods.dev/` and run the network test above before
   announcing the update.

* Never place the secret signing key in the web root or the repository. The
  starfish signing key stays outside `/srv/sods-cache` with mode `0600`; keep an
  offline backup with the maintainers.
* Keep the public key available to clients before rotating keys; publish a new
  key alongside the old one during a transition.
* Clients verify every narinfo signature and NAR hash.
* Host-specific deployment steps are kept in the maintainers' private
  operations notes outside this repository.

## Contact

Report usage or cache availability problems through the project issue tracker:
https://github.com/jwezel/sods/issues

Report security problems privately as described in
[`SECURITY.md`](SECURITY.md).
