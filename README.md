# SODS

**SOftware Distribution System** — install packages from signed binary caches
or build them reproducibly from source.

SODS is a portable package manager written in Python. It keeps packages in a
content-addressed `/sods/store`, installs them into rollbackable profiles, and
can substitute signed packages from `https://cache.sods.dev/`.

[![PyPI](https://img.shields.io/pypi/v/sods)](https://pypi.org/project/sods/)
[![License](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/jwezel/sods)](https://github.com/jwezel/sods/releases)

## Table of contents

* [Install SODS](#install-sods)
* [Install your first packages](#install-your-first-packages)
* [Everyday package commands](#everyday-package-commands)
* [Install Nixpkgs packages](#install-nixpkgs-packages)
* [How installing works](#how-installing-works)
* [Development](#development)
* [Getting help](#getting-help)
* [License](#license)

## Install SODS

Requirements:

* Linux x86-64
* Python 3.12 or newer
* `bwrap` (bubblewrap) with unprivileged user namespaces
* Network access for package downloads and substitutes
* Disk space for the store and build temporary directories

Install the latest release from PyPI into a virtual environment:

```sh
python3 -m venv ~/.local/venvs/sods
export PATH="$HOME/.local/venvs/sods/bin:$PATH"
pip install sods
sods version
```

Alternatively, install from a GitHub release wheel (see
[the releases page](https://github.com/jwezel/sods/releases)) or from source:

```sh
pip install --user git+https://github.com/jwezel/sods.git
```

## Install your first packages

Initialize the canonical store layout used by the public binary cache. The
store directories must be writable by your user:

```sh
sudo install -d -o "$USER" -g "$(id -gn)" /sods/store /sods/state
sods init --store-dir /sods/store --state-dir /sods/state --write-config
sods doctor
```

`--write-config` saves the paths in `~/.config/sods/config.toml`, so later
commands do not need `--store-dir` or `--state-dir`.

Install the self-hosted base set:

```sh
sods install stage4-base
sods list-generations
sods shell
```

`stage4-base` provides bash, coreutils, gawk, grep, gzip, openssl, perl,
pkgconf, python, sed, tar, xz, and zstd on glibc 2.41.

For a per-user store without root:

```sh
sods init --rootless
```

A rootless store uses a different store-path namespace, so substitutes signed
for `/sods/store` are only usable with the canonical layout above.

## Everyday package commands

Run these after `sods init` has saved your configuration:

```sh
# Enter the profile environment.
sods shell

# Run one command in the profile environment.
sods shell --command 'bash --version'

# Show package metadata.
sods describe stage4-base

# Change installed packages.
sods install PACKAGE
sods remove PACKAGE
sods upgrade

# Inspect or roll back profile generations.
sods list-generations
sods roll-back

# Check store integrity or reclaim unreachable paths.
sods store verify
sods gc
```

Use `sods --help` or `sods COMMAND --help` to see all flags and options.

## Install Nixpkgs packages

A growing set of packages imported from Nixpkgs lives in the separate public
repository [`jwezel/sods-packages`](https://github.com/jwezel/sods-packages).
Install it into the same environment as `sods`:

```sh
pip install --no-deps git+https://github.com/jwezel/sods-packages.git
```

SODS discovers the package set through the `sods.package_sets` entry point.
Packages are available by their SODS names, for example:

```sh
sods describe zlib-sods
sods install zlib-sods
```

The public substitute cache is `https://cache.sods.dev/`, signed by
`sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ=`. It contains the
self-hosted base closure and grows incrementally with license-compatible
imported packages. Proprietary/unfree and unknown-license packages are
excluded; corresponding sources are published under
`https://cache.sods.dev/sources/`.

The imported package set is experimental: some packages are incomplete or fail
to build, and a package missing from the binary cache will fall back to
building from source. Not every Nixpkgs package is available.

## How installing works

By default `sods install` uses `https://cache.sods.dev/` and verifies every
narinfo signature and NAR hash. If a requested package is missing from the
cache, SODS downloads its source and builds it locally in a bubblewrap sandbox.

Disable substitution with `--no-substitute`, or configure repositories in
`~/.config/sods/config.toml`:

```toml
store_dir = "/sods/store"
state_dir = "/sods/state"
substitute_urls = ["https://cache.sods.dev/"]
public_keys = ["sods-cache-1:PoEgIIfRg7pl5oTUxRiQNT+lgsNeqUXrhCnMedP0vVQ="]
```

See [`OPERATIONS.md`](OPERATIONS.md) for cache layout, verification, source
publication, and signing-key policy. For a from-source build of the base
closure, see [`CONTRIBUTING.md`](CONTRIBUTING.md) and the tools under
[`tools/`](tools/). Architecture and design notes are in
[`DESIGN.md`](DESIGN.md); importer details are in
[`imports/README.md`](imports/README.md).

## Development

Development requires [Poetry](https://python-poetry.org/docs/#installation) and
the tools in `pyproject.toml`:

```sh
git clone https://github.com/jwezel/sods.git
cd sods
poetry install
poetry run pre-commit install
poetry run pytest -m "not network and not slow"
```

Build temporary directories should be on a filesystem with enough space:

```sh
export TMPDIR="${TMPDIR:-$HOME/.local/tmp/sods/build}"
mkdir -p "$TMPDIR"
```

The slow package-set hash-seed determinism check is excluded from the default
offline suite; run it explicitly with
`poetry run pytest -m slow tests/lang/test_hashseed.py`. See
[`CONTRIBUTING.md`](CONTRIBUTING.md) for workflow details and
[`RELEASING.md`](RELEASING.md) for the release process.

## Getting help

Open an issue at:

**https://github.com/jwezel/sods/issues**

When reporting a build or cache failure, include the OS, architecture, kernel,
`bwrap` and Python versions, the exact command, whether the store is
`/sods/store`, relevant log paths, and the public key used for substitution.

Report security vulnerabilities privately as described in
[`SECURITY.md`](SECURITY.md), and follow
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) in project spaces.

## License

SODS is licensed under the GNU General Public License version 3.0 or later.
See [`LICENSE`](LICENSE) for the full text.

## Acknowledgments

SODS draws on the designs of GNU Guix and Nix, especially their store layout,
derivation model, content-addressed substitutes, and profile management. The
initial toolchain depends on the Guix bootstrap seed and upstream package
sources; ZFS snapshots and Caddy are used for store auditing and HTTPS cache
service respectively.
