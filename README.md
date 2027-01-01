# SODS

**SOftware Distribution System.** A portable, reproducible package manager
written in Python: pure package definitions, canonical derivations, a
content-addressed store, hermetic bubblewrap builds, profiles with rollback,
remote builders, and signed binary substitutes.

[![License](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/jwezel/sods)](https://github.com/jwezel/sods/releases)
[![Host matrix CI](https://github.com/jwezel/sods/actions/workflows/host-matrix.yml/badge.svg)](https://github.com/jwezel/sods/actions/workflows/host-matrix.yml)
[![Signed cache CI](https://github.com/jwezel/sods/actions/workflows/cache-roundtrip.yml/badge.svg)](https://github.com/jwezel/sods/actions/workflows/cache-roundtrip.yml)
[![Public cache](https://github.com/jwezel/sods/actions/workflows/public-cache.yml/badge.svg)](https://github.com/jwezel/sods/actions/workflows/public-cache.yml)

The design rule is:

> **Evaluation is pure; execution is a separate program.**

Package definitions build values. The planner turns those values into
derivations, and the build engine performs the resulting effects.

SODS provides the full package-management loop: evaluate a package, derive its
build, populate a store, assemble profiles, verify closures, and distribute
signed substitutes. Its release criteria are reproducible builds,
host-independent store closures, a self-hosted toolchain, signed substitutes,
and working profiles.

## Table of contents

* [Introduction](#introduction)
* [Installation](#installation)
* [Quick start](#quick-start)
* [Usage](#usage)
  * [Inspect and manage a store](#inspect-and-manage-a-store)
  * [Build the self-hosted base](#build-the-self-hosted-base)
  * [Install a profile](#install-a-profile)
  * [Publish and consume a signed cache](#publish-and-consume-a-signed-cache)
  * [Use remote builders and the daemon](#use-remote-builders-and-the-daemon)
  * [Development workflow](#development-workflow)
* [Current baseline and next steps](#current-baseline-and-next-steps)
* [Getting help](#getting-help)
* [Contributing](#contributing)
* [License](#license)
* [Acknowledgments](#acknowledgments)

## Introduction

SODS provides a complete software-distribution foundation:

* content-addressed `/sods/store` paths,
* immutable `.drv` derivations and canonical hashing,
* recursive reference discovery and closure queries,
* isolated builds under `bwrap`,
* profiles, generations, and rollback,
* Ed25519-signed narinfo substitutes with xz-compressed NARs,
* local daemons and remote builder transports,
* package definitions written directly in Python.

The current baseline is a self-hosted x86-64 Linux toolchain and a
13-package initial base set:

```text
bash, coreutils, gawk, grep, gzip, openssl, perl,
pkgconf, python, sed, tar, xz, zstd
```

They are built against the project’s own `glibc-2.41-stage4`. The runtime
closure consists of those 13 package outputs plus the stage-4 C library, forming
a self-contained base environment.

More detail lives in:

* [`DESIGN.md`](DESIGN.md): architecture, hashing, store, sandbox, profiles,
  substitutes, and daemon protocol.
* [`ROADMAP.md`](ROADMAP.md): current milestones and next actions.
* [`OPERATIONS.md`](OPERATIONS.md): public substitute repository, cache layout,
  consumption, and verification.
* [`DEVNOTES.md`](DEVNOTES.md): implementation notes and development gotchas.

## Installation

### Prerequisites

Required for use and builds:

* Linux x86-64 (other architectures are not part of the current baseline)
* Python 3.12 or newer
* `bwrap` (bubblewrap) with unprivileged user namespaces
* Network access for source downloads, bootstrap binaries, and substitutes
* Enough disk space for the populated store and build temporary directories

Optional:

* [Poetry](https://python-poetry.org/docs/#installation), for development from a
  source checkout
* `git`, for remote-builder examples and source checkouts
* ZFS, for snapshots of `/sods/store` and `/sods/state`
* Caddy or another HTTPS static file server, for cache publication

### Install a release

Install the latest wheel from the GitHub releases:

```sh
python3 -m venv ~/.local/venvs/sods
~/.local/venvs/sods/bin/pip install \
  https://github.com/jwezel/sods/releases/download/v0.2.0/sods-0.2.0-py3-none-any.whl
~/.local/venvs/sods/bin/sods version
```

Or install from source with `pip` (no Poetry required):

```sh
pip install --user git+https://github.com/jwezel/sods.git
sods version
```

### Initialize SODS

Use `sods init` to create the store, state directories, and database. For the
canonical layout used by the public substitute repository:

```sh
sudo install -d -o "$USER" -g "$(id -gn)" /sods/store /sods/state
sods init --store-dir /sods/store --state-dir /sods/state --write-config
```

`--write-config` saves the paths in `~/.config/sods/config.toml` so later
commands use them without flags. For a per-user (rootless) store:

```sh
sods init --rootless
```

A rootless store uses a different store-directory hash namespace, so public
substitutes signed for `/sods/store` are only usable with the canonical store.
Use the canonical layout to consume `https://cache.sods.dev/`.

Check prerequisites and paths with:

```sh
sods doctor
```

### Install from the public cache

The CLI substitutes from the public repository at `https://cache.sods.dev/`
with its pinned key by default; packages missing from the cache fall back to
building. Disable that with `--no-substitute`, or configure URLs and keys in
`~/.config/sods/config.toml`.

```sh
sods install stage4-base
sods list-generations
sods shell
```

### Development install

```sh
git clone https://github.com/jwezel/sods.git
cd sods
poetry install
poetry run pre-commit install
```

Poetry creates the project virtual environment and installs the CLI as `sods`.
Use `poetry run ...` from the repository, or activate the environment first:

```sh
poetry shell
sods version
```

Build temporary directories also need substantial space and inode capacity.
Set a persistent location before starting a large build:

```sh
export TMPDIR="${TMPDIR:-$HOME/.local/tmp/sods/build}"
mkdir -p "$TMPDIR"
```

## Quick start

The examples below use `poetry run` for a source checkout; when SODS is
installed from a release, run `sods` directly.

Run the offline test suite and inspect the package registry:

```sh
poetry run pytest -m "not network and not slow"
poetry run sods describe stage4-base
```

The offline test suite covers the core, store, planner, engine, profiles,
daemon, and CLI. Additional network-backed conformance checks are available
through `poetry run pytest -m network`.

The slow package-set hash-seed determinism check is excluded from the default
offline suite. Run it explicitly with
`poetry run pytest -m slow tests/lang/test_hashseed.py`; it is also scheduled as
a periodic Hermes cron check.

Create and verify a small temporary store without building packages:

```sh
poetry run sods store \
  --store-dir /tmp/sods-demo-store \
  --db /tmp/sods-demo.sqlite \
  add-text --name hello "world"

poetry run sods store \
  --store-dir /tmp/sods-demo-store \
  --db /tmp/sods-demo.sqlite \
  verify
```

The first command prints the newly added store path. The second verifies every
registered path against its NAR hash and metadata.

To build the full self-hosted store, continue with
[Build the self-hosted base](#build-the-self-hosted-base). It is a from-source
operation and normally takes hours on the first cold run.

## Usage

### Inspect and manage a store

The `sods store` subcommands operate directly on a store directory and SQLite
database.

```sh
# Add a file or directory recursively.
poetry run sods store \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  add --name demo /path/to/source

# Add a text file and query the resulting path.
poetry run sods store \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  add-text --name message "hello"

poetry run sods store \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  query /sods/store/PATH --closure

poetry run sods store \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  verify

poetry run sods store \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  gc --root /sods/state/profiles/default
```

`verify` checks NAR hashes, path metadata, references, and derivers. GC keeps
paths reachable from the supplied roots unless `--all` is explicitly used.

### Build the self-hosted base

The initial store is built in two stages: first the compiler/C-library
toolchain, then the 13-package stage-4 base.

#### 1. Build the toolchain and stage-4 glibc

```sh
poetry run python tools/build_selfhosted.py \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --log-dir "${TMPDIR:-$HOME/.local/tmp/sods}/logs/selfhost" \
  --verify-closure
```

Expected results:

```text
gcc-12.5.0-stage3: closure=4 seed-nodes=0
glibc-2.41-stage4: closure=1 seed-nodes=0
```

#### 2. Build the stage-4 base packages

```sh
poetry run python tools/build_stage4_base.py \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --log-dir "${TMPDIR:-$HOME/.local/tmp/sods}/logs/base" \
  --verify-closure
```

Expected result:

```text
stage-4 base closure: 14 nodes, 0 seed nodes
```

Add `--check` to either tool to rebuild registered outputs and compare their
NAR hashes. Rebuilding with `--check` substantially increases the build time.

The tools build their dependencies automatically. The first run from an empty
store takes hours; existing store paths make later runs incremental because
the store acts as the memo table.

### Install a profile

Once the base packages are registered, install the `stage4-base` group:

```sh
poetry run sods install \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --state-dir /sods/state \
  --profile default \
  stage4-base
```

Inspect and use the profile:

```sh
poetry run sods list-generations \
  --state-dir /sods/state \
  --profile default

poetry run sods shell \
  --state-dir /sods/state \
  --profile default
```

Rollback:

```sh
poetry run sods roll-back \
  --state-dir /sods/state \
  --profile default
```

The `stage4-base` group expands to the 13 suffixed registry entries. These
names give each self-hosted package an address in the registry, allowing profiles
to select the stage-4 collection directly.

### Publish and consume a signed cache

Generate a persistent key pair:

```sh
poetry run sods cache keygen \
  --secret "$HOME/.config/sods/cache.key" \
  --public "$HOME/.config/sods/cache.pub" \
  --name sods-cache-1
```

Export the full stage-4 closure, sign it, and compress its NARs with xz:

```sh
poetry run python tools/publish_stage4_cache.py \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  --cache-dir /srv/sods-cache \
  --log-dir "${TMPDIR:-$HOME/.local/tmp/sods}/logs/publish" \
  --base-set \
  --secret-key "$HOME/.config/sods/cache.key" \
  --key-name sods-cache-1
```

Serve the resulting directory with any static HTTPS server:

```sh
poetry run sods cache serve \
  --cache /srv/sods-cache \
  --listen 127.0.0.1:8080
```

The public substitute repository is `https://cache.sods.dev/`, signed by
`sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ=`. It serves the
self-hosted stage-4 closure and grows incrementally with license-compatible
packages from the imported `sods-packages` set; proprietary/unfree or
unknown-license packages are excluded, and corresponding sources for published
packages are under `https://cache.sods.dev/sources/`. See
[`OPERATIONS.md`](OPERATIONS.md) for the cache layout, verification, source
publication, and the no-mirror policy (all cache data stays on starfish). A
public cache is experimental: imported packages can fail to build or be
incomplete. A local development endpoint remains at `https://cache.sods.test/`.

Substitute a store path from an empty target store:

```sh
poetry run sods substitute \
  --store-dir /sods/store \
  --db /tmp/consume.sqlite \
  --url https://cache.sods.dev/ \
  --public-key "$(cat "$HOME/.config/sods/cache.pub")" \
  /sods/store/PATH
```

Then verify the target store and run the substituted package. Substituters can
provide multiple `--public-key` values for key rotation.

### Use remote builders and the daemon

Run a single-user daemon over a Unix socket:

```sh
poetry run sods daemon \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite
```

In another shell, use it for a build:

```sh
poetry run sods build --daemon \
  --store-dir /sods/store \
  --db /sods/state/db/db.sqlite \
  ./build.drv
```

A remote builder can also be started through SSH or another command:

```sh
poetry run sods build \
  --builder-command "ssh host sods builder --stdio" \
  ./build.drv
```

The remote process speaks the same framed JSON/NAR transport used by the
daemon. The builder owns its store and database; store paths are validated and
transferred as content-addressed NARs. Example systemd units for the daemon
are in [`contrib/systemd`](contrib/systemd).

### Development workflow

Useful checks:

```sh
poetry run pytest -m "not network and not slow"
poetry run pytest -m network
poetry run basedpyright
poetry run black --check src tests tools
poetry run lint-imports
poetry run pre-commit run --all-files
```

Network-marked tests use external sources and conformance fixtures. They can be
selected explicitly. The `slow` marker identifies longer real-world checks.

## Importing packages from Nix

The Nix importer converts selected Nixpkgs attributes into SODS package
definitions. Generated packages, the registry manifest, and the triage queue
live in the separate public repository
[`jwezel/sods-packages`](https://github.com/jwezel/sods-packages); this
repository keeps only the tooling and inputs (`tools/nix_import.py`,
`tools/nix_import_all.py`, `tools/nix-docker`, `imports/nix/eval-package.nix`,
`imports/nix/nixpkgs.rev`, and `imports/nix/targets.txt`).

Run the importer locally with Nix installed, writing into a checkout of
`sods-packages`:

```sh
python tools/nix_import.py --targets imports/nix/targets.txt \
  --output-repo /path/to/sods-packages
```

Successful conversions are written to
`src/sods_packages/imported/` in the output repository. Packages that cannot
be converted automatically are placed in `imports/queue/nix/*.json` there with
the error and raw Nix metadata for triage; see
[`imports/README.md`](imports/README.md). SODS discovers the installed package
set through the `sods.package_sets` entry-point group; install `sods` first,
then `sods-packages`.

To evaluate Nixpkgs metadata without installing Nix on the host, point the
importer at the Docker wrapper: `python tools/nix_import.py --nix-bin
"$PWD/tools/nix-docker"`. See [`imports/README.md`](imports/README.md).

For the unattended all-Nixpkgs worker used on starfish, see
[`imports/README.md`](imports/README.md) and
`contrib/systemd/sods-nix-import.service`.

## Current baseline and next steps

* **Platform:** x86-64 Linux is the current build and runtime baseline, using
  `bwrap` for isolated builds.
* **Store:** `/sods/store` is the canonical production store root. A store
  directory is part of its path hashes, so each root forms its own consistent
  store namespace.
* **Packages:** the initial self-hosted collection provides bash, coreutils,
  gawk, grep, gzip, openssl, perl, pkgconf, python, sed, tar, xz, and zstd, all
  built against the stage-4 C library.
* **Builds:** a cold self-hosted build compiles the toolchain and base packages
  from source. Existing store objects make subsequent builds incremental.
* **Cache distribution:** signed xz caches are published at
  `https://cache.sods.dev/` with key `sods-cache-1`, and have been verified
  over HTTPS. The starfish catch-up service (`sods-public-store.timer`) builds
  license-compatible imported packages every 8 hours and publishes their
  closures and corresponding sources; proprietary and unknown-license packages
  are excluded. The store is experimental and not every imported package is
  expected to build.

## Getting help

Please open an issue at:

**https://github.com/jwezel/sods/issues**

When reporting a build or cache failure, include:

* the OS, architecture, kernel, `bwrap`, and Python versions,
* the exact `sods` or `tools/...` command,
* whether the store directory is `/sods/store`,
* relevant paths from `--log-dir`,
* the public key used for a substitution attempt.

The repository’s `DESIGN.md`, `ROADMAP.md`, `OPERATIONS.md`, and `DEVNOTES.md`
are the best starting points for understanding intended behavior, public cache
usage, and development notes.
Please report security vulnerabilities privately as described in
[`SECURITY.md`](SECURITY.md), and follow [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)
in project spaces.

## Contributing

Contributions are welcome. For substantial changes, open an issue first so the
design and scope can be agreed before work begins. See
[`CONTRIBUTING.md`](CONTRIBUTING.md) for workflow details,
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) for community expectations,
[`SECURITY.md`](SECURITY.md) for private vulnerability reporting, and
[`RELEASING.md`](RELEASING.md) for the release process. User-visible changes
are tracked in [`CHANGELOG.md`](CHANGELOG.md).

Before submitting a pull request:

```sh
poetry run pre-commit run --all-files
poetry run pytest -m "not network and not slow"
```

For changes affecting hashing, the sandbox, profiles, substitutes, or CI, also
run the relevant network tests when the required external resources are
available. Keep the purity and layering contracts enforced by `import-linter`;
package definitions should remain declarative values, with effects confined to
the build engine.

## License

SODS is licensed under the GNU General Public License version 3.0 or later.
See [`LICENSE`](LICENSE) for the full text.

## Acknowledgments

SODS draws heavily on the designs of GNU Guix and Nix, especially their store
layout, derivation model, content-addressed substitutes, and profile
management. Their public documentation and implementations provide useful
external oracles for store-path math and binary-cache behavior.

The initial toolchain depends on the Guix bootstrap seed and the upstream
sources of the packages described in this repository. ZFS snapshots make the
local store state auditable and reversible; Caddy provides the current HTTPS
cache endpoint. The README structure follows the
[readmine](https://github.com/mhucka/readmine) template.
