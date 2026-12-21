# Nix import queue

`tools/nix_import.py` attempts to convert Nixpkgs attributes into SODS package
modules under `src/sods/pkgs/imported/`. A successful conversion writes the
module plus `imports/nix/imported.json` (the generated registry manifest).
Anything that cannot be converted automatically is written to
`imports/queue/nix/<slug>.json` with:

- `attr`: the Nixpkgs attribute path
- `nixpkgs_rev`: the pinned Nixpkgs commit
- `status`: always `needs-triage` for queued entries
- `error`: why automatic conversion failed
- `metadata`: the raw `nix eval` JSON when evaluation succeeded, otherwise `null`

To triage a queue entry, an agent or developer should either extend
`src/sods/importers/nix.py`/`imports/nix/eval-package.nix` so the package
converts automatically, or hand-write a package in `src/sods/pkgs/packages/`
and remove the corresponding queue file. Re-running the importer removes a
stale queue entry when the same attr later converts successfully.

Run offline with committed fixtures:

```sh
python tools/nix_import.py --metadata-dir tests/fixtures/nix/import
```

Run against real Nixpkgs (requires `nix` with flakes):

```sh
python tools/nix_import.py
```

The GitHub Actions workflow `.github/workflows/nix-import.yml` runs the same
tool and opens a pull request containing successful modules and queue entries.
