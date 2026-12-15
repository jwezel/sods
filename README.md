# SODS

**SOftware Distribution System.** A portable, Guix-inspired package manager
written in Python: pure package definitions, canonical derivations, a
content-addressed store, hermetic bubblewrap builds, profiles with rollback,
remote builders, and signed binary substitutes.

[![License](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Host matrix CI](https://github.com/jwezel/sods/actions/workflows/host-matrix.yml/badge.svg)](https://github.com/jwezel/sods/actions/workflows/host-matrix.yml)
[![Signed cache CI](https://github.com/jwezel/sods/actions/workflows/cache-roundtrip.yml/badge.svg)](https://github.com/jwezel/sods/actions/workflows/cache-roundtrip.yml)

The design rule is:

> **Evaluation is pure; execution is a separate program.**

Package definitions build values. The planner turns those values into
derivations, and the build engine is the only layer that performs effects.

SODS is not an operating-system distribution and does not attempt to reproduce
Guix’s builder byte-for-byte. Its release gates are reproducible builds,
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
* [Known issues and limitations](#known-issues-and-limitations)
* [Getting help](#getting-help)
* [Contributing](#contributing)
* [License](#license)
* [Acknowledgments](#acknowledgments)

## Introduction

SODS provides the mechanics that make Guix and Nix useful:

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
closure of that profile is 14 store paths—13 packages plus glibc—and contains
no bootstrap, stage-2, or host-toolchain references.

More detail lives in:

* [`DESIGN.md`](DESIGN.md): architecture, hashing, store, sandbox, profiles,
  substitutes, and daemon protocol.
* [`ROADMAP.md`](ROADMAP.md): current milestones and next actions.
* [`MEMORY.md`](MEMORY.md): implementation notes and operational decisions.

## Installation

### Prerequisites

Required for development and builds:

* Linux x86-64 (other architectures are not part of the current baseline)
* Python 3.12 or newer
* [Poetry](https://python-poetry.org/docs/#installation)
* `bwrap` (bubblewrap)
* Network access for source downloads and bootstrap binaries
* Enough disk space for the populated store and build temporary directories

Optional but used by the production workflow:

* ZFS, for `/sods/store` and `/sods/state` snapshots
* Caddy or another HTTPS static file server, for cache publication
* `git`, for remote-builder examples

### Install SODS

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

### Production paths

The canonical store location is `/sods/store`; the database, profiles, logs,
and GC roots live under `/sods/state`.

```sh
sudo mkdir -p /sods/store /sods/state/db /sods/state/log
sudo chown -R "$USER": /sods/store /sods/state
```

Build temporary directories also need substantial space and inode capacity.
Set a persistent location before starting a large build:

```sh
export TMPDIR="${TMPDIR:-$HOME/.local/tmp/sods/build}"
mkdir -p "$TMPDIR"
```

## Quick start

Run the offline test suite and inspect the package registry:

```sh
poetry run pytest -m "not network"
poetry run sods describe stage4-base
```

The current offline suite contains 583 tests; network-dependent oracle tests
are selected separately with `poetry run pytest -m network`.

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

The `stage4-base` group expands to the 13 suffixed registry entries. Keeping
those names distinct from the host-toolchain package registry avoids mixing
converted and self-hosted packages in one profile.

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

The project’s local production endpoint uses Caddy at
`https://cache.sods.test/`; its configuration is described in `MEMORY.md`.

Substitute a store path from an empty target store:

```sh
poetry run sods substitute \
  --store-dir /sods/store \
  --db /tmp/consume.sqlite \
  --url https://cache.sods.test/ \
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
transferred as content-addressed NARs.

### Development workflow

Useful checks:

```sh
poetry run pytest -m "not network"
poetry run pytest -m network
poetry run basedpyright
poetry run black --check src tests tools
poetry run lint-imports
poetry run pre-commit run --all-files
```

Network-marked tests require external sources or oracles and are skipped unless
selected. The `slow` marker identifies longer real-world checks.

## Known issues and limitations

* The store directory is part of every store-path hash. A cache built for
  `/sods/store` cannot be consumed directly at another store root without
  rebuilding or rewriting the published cache.
* The complete initial store is not published to a public, high-capacity
  object-store endpoint. GitHub raw caching and the local Caddy deployment
  provide working signed-cache paths, but individual GitHub raw objects are
  limited to 100 MB and a dedicated CDN/bucket remains future work.
* A cold self-hosted build is expensive: hours of compilation and several
  gigabytes of temporary and store space. Repeated builds depend on the store
  cache and warm Actions cache availability.
* The current baseline is x86-64 Linux with `bwrap`. Nested user namespaces
  are not available in some CI containers; the related stdio transport tests
  detect that restriction and skip there.
* The self-hosted base intentionally uses version-suffixed package names
  (`bash-stage4`, `coreutils-stage4`, and so on) so it can coexist with the
  original host-toolchain package definitions.
* Package coverage currently ends with the initial stage-4 base set. More
  libraries, applications, architecture support, and a public long-lived cache
  host remain future work.

## Getting help

Please open an issue at:

**https://github.com/jwezel/sods/issues**

When reporting a build or cache failure, include:

* the OS, architecture, kernel, `bwrap`, and Python versions,
* the exact `sods` or `tools/...` command,
* whether the store directory is `/sods/store`,
* relevant paths from `--log-dir`,
* the public key used for a substitution attempt.

The repository’s `DESIGN.md`, `ROADMAP.md`, and `MEMORY.md` are the best
starting points for understanding intended behavior versus operational state.

## Contributing

Contributions are welcome. For substantial changes, open an issue first so the
design and scope can be agreed before work begins.

Before submitting a pull request:

```sh
poetry run pre-commit run --all-files
poetry run pytest -m "not network"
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
