# Nix import inputs and tooling

This directory contains the input files for the Nix importer that stay in the
`sods` repository: `nix/eval-package.nix`, `nix/nixpkgs.rev`, and
`nix/targets.txt`. The importer code lives in `src/sods/importers/nix.py` and
`tools/nix_import.py`.

Generated output does **not** live here. Package modules
(`src/sods_packages/imported/`), the registry manifest
(`imports/nix/imported.json`), and the triage queue
(`imports/queue/nix/<slug>.json`) are written to a separate checkout of
[`jwezel/sods-packages`](https://github.com/jwezel/sods-packages). Both
`tools/nix_import.py` and `tools/nix_import_all.py` take `--output-repo`
(default: `--repo-root`) to select that checkout, while continuing to read
`eval-package.nix` and `nixpkgs.rev` from the code repository.

Each queued entry contains:

- `attr`: the Nixpkgs attribute path
- `nixpkgs_rev`: the pinned Nixpkgs commit
- `status`: `needs-triage` for queued failures, `unsupported-platform` for
  packages Nixpkgs does not provide on the import host platform,
  `already-provided` for attrs whose package name is already provided by a
  built-in SODS core package, `already-queued` for attrs of a package
  whose repair already has a triage entry under another attribute,
  `not-a-package` for source-less Nix build hooks, stdenv environments
  (`stdenv` and `*Stdenv` variants), and similar non-package
  derivations, `unknown-attribute` for attributes the pinned Nixpkgs does not
  define (no triage session can add them), and `source-unavailable` for
  local-path sources, URL-less
  `requireFile`/fetch derivations, `applyPatches`-style patched source
  wrappers (whose passthru hash belongs to the unpatched fetch), and
  unsupported VCS schemes (all but `needs-triage` stay out of the triage loop)
- `error`: why automatic conversion failed
- `metadata`: the raw `nix eval` JSON when evaluation succeeded, otherwise `null`
- `canonical`: for `already-queued`, the attribute whose queue entry triages
  the package

Nixpkgs exposes the same package under several attributes (versioned attrs,
stdenv or wrapper variants, `-with-plugins` aliases). Each would fail
conversion the same way and queue its own triage session and dependency graph.
The importer therefore keeps one `needs-triage` entry per package name and
records the sibling attributes as `already-queued` without metadata. A parked
sibling becomes pending again once its canonical entry leaves triage, because
the cause of the shared failure (an importer bug or a missing wrapper source)
may then be resolved for the sibling as well. When the canonical entry's
package is imported into the manifest, re-evaluating the sibling records it in
that manifest entry's `aliases` list instead of queueing it for triage, since
triage would only rediscover the already imported package.

## Source metadata resolution

`imports/nix/eval-package.nix` recovers a fetchable source from wrapper
derivations by following `unwrapped`, `unresholved`, `originalSrc`, `paths`
attrset children, nested `.src` wrapper attributes (for example
`certificate-ripper.src.src`), and sibling attributes (`<attr>-unwrapped`,
`<pname>-unwrapped`, suffix-stripped variants such as `-wrapped`,
`-all-wrapped`, `-with-plugins`, `-with-packages`, `-full`, and `pname`).
`ftp://` URLs are accepted alongside HTTP(S). Wrappers whose final derivation
contains no source and no inspectable sibling (FHS/binary wrappers, Ruby
`bundlerApp`, packages whose source appears only in `runScript`) remain
`missing source metadata` queue entries and are handled by manual triage.
Source-less Nix build hooks (`*-hook` pnames) and stdenv environments
(attribute sets exposing `mkDerivation` and `hostPlatform`, such as `stdenv`
or `clangStdenv`) are recorded as `not-a-package`;
local-path sources, URL-less sources (`requireFile`, `fetchcvs`, custom
downloads), `applyPatches`-style patched source wrappers (which passthru the
unpatched fetch's `url`/`outputHash` without its own `outputHashMode`), and
unsupported VCS schemes (`lp:` Bazaar) are recorded as
`source-unavailable` and excluded from triage.

## Blacklist filters

`imports/nix/blacklist.json` holds data filters for packages that should never
be imported. The file is an object with a `filters` list; each filter maps
dotted field paths to expected values (all fields in one filter must match, and
any matching filter blacklists the package):

```json
{
  "filters": [
    {
      "metadata.platforms": {
        "startswith": "aarch"
      }
    }
  ]
}
```

Fields are resolved against the queue-entry/data record (for example
`attr`, `metadata.platforms`, or deeper metadata keys). A field condition can
be a JSON scalar/list compared for equality (a scalar also matches a singleton
list), or an operator object such as `{"startswith": "aarch"}`. The
`startswith` operator matches a string field, or a list field whose non-empty
elements all start with the prefix; so the default filter matches packages
whose platform set is entirely `aarch*` (for example `["aarch64-linux"]` or
`["aarch64-darwin"]`), not mixed packages that also support `x86_64-linux`.
Additional fields and filters can be added without code changes; the worker
restarts when the blacklist file changes.

A matching package is not converted. Any existing queue entry for it is
deleted, and the output repository records it in `imports/nix/blacklisted.json`
(with its `nixpkgs_rev` and matching filter) so pending-attr selection treats
it as processed for that revision instead of evaluating it again. Remove its
entry from `blacklisted.json` (or change the pinned revision) to re-evaluate
it later.

## Dependency output references

`eval-package.nix` also returns the package's `drvPath` and a
`dependencyGraph` of explicit derivation inputs (`nativeBuildInputs`,
`buildInputs`, `propagatedBuildInputs`) that have a fetchable source (URL and
hash). The graph maps each dependency derivation path to its metadata and the
dependency keys it needs. The importer converts these dependencies recursively
and emits them as generated package modules before rendering the root package
with `inputs=(...)`, so SODS builds dependencies first. Dependency modules are
recorded in `imported.json` with synthetic `dependency:<drvPath>` attrs.

Dependencies that do not convert yet (unsupported build system, name
collision, cycle, or a graph larger than 128 packages) queue the root package
without writing partial dependency modules. The queue error names both the
root attribute and the blocking dependency (`<attr>: dependency <pname>:
<error>`), so a dependency failure is distinguishable from a root failure.
Dependencies without a fetchable source (hooks such as `nuke-refs`, which
carry a local-path `src` without URL
or hash, and bootstrap helpers) still use the host toolchain bridge and are
skipped when planning the dependency graph; replacing that bridge with pure
SODS bootstrap packages is a separate migration. Nixpkgs graphs also list the
same package name on several derivations (bootstrap variants or different
versions); because SODS packages are identified by name, the planner reuses
the first already imported or planned module for duplicate names instead of
failing the import, including when the duplicate is a deeper override of the
root package (for example a test dependency cycle such as `atf` -> `kyua` ->
`atf` without install checks). Dependencies whose name matches an existing
core SODS package (for example `bash`, `zlib`, or `bison`) likewise reuse that
package through `package_by_name(...)` in the generated `inputs`.

Renamed Nixpkgs attribute aliases (`warnAlias`) are detected from the
`evaluation warning: '<old>' has been renamed to '<new>'` emitted by Nix. When
the canonical attribute is already in the manifest, the importer records the
alias in the manifest entry's `aliases` list instead of importing the same
package again, and removes any stale queue entry for the alias. The batch
importer treats manifest aliases as processed alongside their canonical
attribute.

Module names are derived from the package name, so names that sanitize to the
same Python identifier (for example `avro-c` and `avro-c++`, which both yield
`nix_avro_c`) would otherwise overwrite each other's generated module and leave
a manifest entry pointing at a package with a different name, which makes the
whole generated package set fail to load. When the plain module name is owned
by another manifest package, the importer appends a digest of the package name
(`nix_avro_c_3336041f`); the mapping is deterministic, and the build-system and
check-skip refreshers only touch the module their graph node actually owns.

Python and Cargo packages built through the host toolchain bridge likewise keep
their interpreter, compiler, and test-only dependency graphs out of `inputs`;
Python `dist` outputs are populated from a source distribution when `setup.py`
is present. Dependency names that match a built-in SODS package (for example
`bash` or `zlib`) are reused from `sods.pkgs` instead of importing a duplicate
package.

To triage a queue entry, an agent or developer should either extend
`src/sods/importers/nix.py`/`imports/nix/eval-package.nix` so the package
converts automatically, or hand-write a package in `src/sods/pkgs/packages/`
and remove the corresponding queue file from `sods-packages`. Re-running the
importer removes a stale queue entry when the same attr later converts
successfully.

Run offline with committed fixtures, writing to a `sods-packages` checkout:

```sh
python tools/nix_import.py --metadata-dir tests/fixtures/nix/import \
  --output-repo /home/j/Projects/python/sods-packages
```

Run against real Nixpkgs (requires `nix` with flakes):

```sh
python tools/nix_import.py --output-repo /home/j/Projects/python/sods-packages
```

There is no GitHub Actions import workflow in `sods`; the starfish systemd
worker is the long-running automation and opens no pull requests.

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

## All-packages worker on starfish

The long-running worker enumerates every top-level derivation in the pinned
Nixpkgs `legacyPackages.x86_64-linux` and runs batches until every attribute
has either a generated module or a queue entry in the separate checkout:

```sh
python tools/nix_import_all.py --repo-root /home/j/sods-import/sods \
  --output-repo /home/j/sods-import/sods-packages \
  --nix-bin "$PWD/tools/nix-docker" --publish
```

State is derived from `imports/nix/imported.json` and
`imports/queue/nix/*.json` in the output repository: attributes with an
outcome for the current `nixpkgs.rev` are skipped, so restarting the process
or host resumes where it stopped. `--max-batches` is for smoke tests; omit it
for the full run.

On starfish the worker runs as the systemd unit
`contrib/systemd/sods-nix-import.service` from a dedicated clone at
`/home/j/sods-import/sods`, and publishes batches to the separate clone at
`/home/j/sods-import/sods-packages` (`jwezel/sods-packages`). Check progress
with:

```sh
ssh starfish.ocean 'systemctl status sods-nix-import --no-pager; journalctl -u sods-nix-import -n 30 --no-pager'
```
