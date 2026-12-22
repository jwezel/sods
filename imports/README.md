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

## Running Nix evaluation without installing Nix on the host

Nixpkgs is a Nix-language program: source URLs, hashes, build inputs, and
metadata are only available after evaluation. Raw HTTPS downloads of Nixpkgs
files or binary-cache narinfos cannot replace the evaluator. However, the
evaluator can run in Docker instead of a host install:

```sh
python tools/nix_import.py --nix-bin "$PWD/tools/nix-docker"
```

`tools/nix-docker` runs the pinned `nixos/nix` image with a persistent
`sods-nix-store` Docker volume mounted at `/nix`, the repository mounted at the
same absolute path, and flakes enabled. `evaluate_nix_package()` passes
`SODS_REPO_ROOT` so the container can import the repository's
`imports/nix/eval-package.nix`. Source archives are still downloaded by SODS
via ordinary HTTPS using the converted `source.url`; Nix never builds or
downloads package outputs for this import workflow.

On starfish, use the wrapper instead of installing Nix:

- Do not run the Nix installer or install `nix-bin` on the host.
- Verify Docker and pull the pinned image:
  ```sh
  docker --version
  docker pull nixos/nix:2.34.8@sha256:c03c1081ba8fb98528dee2a677dee6f42bdddb6b90e1c14c67aba8c1e31ed4bb
  ```
- The worker's `ExecStart` must pass
  `--nix-bin /home/j/sods-import/sods/tools/nix-docker`.
- For the future `tools/nix_import_all.py` from the worker plan, add
  `--nix-bin` (default `nix`) and forward it to `nix_import.run_import()` and
  `run_all()` exactly as `tools/nix_import.py` does.

## All-packages worker on starfish

The long-running worker enumerates every top-level derivation in the pinned
Nixpkgs `legacyPackages.x86_64-linux` and runs batches until every attribute
has either a generated module or a queue entry:

```sh
python tools/nix_import_all.py --repo-root /home/j/sods-import/sods --nix-bin "$PWD/tools/nix-docker" --publish
```

State is derived from `imports/nix/imported.json` and
`imports/queue/nix/*.json`: attributes with an outcome for the current
`nixpkgs.rev` are skipped, so restarting the process or host resumes where it
stopped. `--max-batches` is for smoke tests; omit it for the full run.

On starfish the worker runs as the systemd unit
`contrib/systemd/sods-nix-import.service` from a dedicated clone at
`/home/j/sods-import/sods`. Check progress with:

```sh
ssh starfish.ocean 'systemctl status sods-nix-import --no-pager; journalctl -u sods-nix-import -n 30 --no-pager'
```
