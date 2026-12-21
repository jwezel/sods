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
* `/paths.json` — package names, output paths, and the published closure

It is served over HTTPS only, with:

* `GET` and `HEAD` allowed; `POST`, `PUT`, and `DELETE` return `405`
* `Cache-Control: public, max-age=31536000, immutable` on `/nar/*`
* `Cache-Control: public, max-age=3600` on `*.narinfo`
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
options. Signature failures abort; a missing substitute falls back to building.

Verify the repository end to end:

```sh
poetry run pytest -m network tests/network/test_public_cache.py
```

The test pins the key above, verifies the baseline narinfo signature and NAR
hashes, checks `/paths.json`, and confirms write methods are rejected.

## Publishing and mirroring

`tools/publish_stage4_cache.py --base-set --secret-key … --key-name
sods-cache-1` builds and signs the closure into a cache directory. Publish by
copying that directory to any static HTTPS host that preserves the layout.

* Never place the secret signing key in the web root or in the repository.
* Keep the public key available to clients before rotating keys; publish a new
  key alongside the old one during a transition.
* A mirror only needs the static files; clients verify every narinfo signature
  and NAR hash, so mirrors cannot alter verified content.
* Changes to the published closure should update `/paths.json` and be verified
  with the network test before announcement.

## Contact

Report usage or cache availability problems through the project issue tracker:
https://github.com/jwezel/sods/issues

Report security problems privately as described in
[`SECURITY.md`](SECURITY.md).
