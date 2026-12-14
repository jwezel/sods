# Guix source fixtures

These fixtures are snapshots of real Guix package definitions used by the
source-metadata compatibility tests. They are test data for checking source
hashes and source addressing, not part of the active package-manager roadmap.

- Pinned Guix commit: `9c91d4c7849d4436b08ac07b28ad185cbd53575c`
- Upstream: `https://codeberg.org/guix/guix` (the GitHub mirror is dead)
- Each `<package>.scm` is the exact `define-public` form extracted from the
  pinned tree.
- Each `<package>.json` is the transcription used by tests.

Schema:

```json
{
  "guix_commit": "…",
  "package": "…",
  "name": "…",
  "version": "…",
  "source": {
    "method": "url-fetch | git-fetch",
    "guix_uri": "… or [ … ]",
    "fetch_url": "URL used by the network test",
    "commit": "… for git-fetch",
    "sha256_base32": "Nix base32, exactly as in the Guix source",
    "recursive": false,
    "nar_size": 0
  },
  "build_system": "…",
  "outputs": ["out"],
  "inputs": [],
  "native_inputs": [],
  "patches": [],
  "note": "…"
}
```

A package whose Guix version is a base plus a patch series may record
`source_version` (the tarball version) for the `.scm` snapshot check.

For `url-fetch`, `recursive` is false and `sha256_base32` is the flat file
hash. For `git-fetch`, `recursive` is true and `sha256_base32` is the NAR hash
of the checkout, so the network test clones the pinned commit and NAR-hashes
the tree without `.git`.

Network tests live in `tests/network/test_guix_sources.py` and are skipped by
default. Run them with `poetry run pytest -m network`.
