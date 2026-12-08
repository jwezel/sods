# SODS — Notes and gotchas

Things learned the hard way, kept so they are not rediscovered. Organised by
topic; append rather than rewrite.

---

## Guix

- The `guix-mirror/guix` GitHub mirror is **dead** ("Out of service", broken
  December 2023). Its `README` says to use `https://codeberg.org/guix/guix`.
  Raw file access works there:
  `https://codeberg.org/guix/guix/raw/branch/master/gnu/packages/base.scm`.
- Savannah cgit (`git.savannah.gnu.org/cgit/guix.git/plain/...`) returned 502
  during this work. Codeberg was reliable.
- Pinned Guix commit used for fixtures:
  `9c91d4c7849d4436b08ac07b28ad185cbd53575c`.
- GNU hello is in `gnu/packages/base.scm`, not `hello.scm`. Version 2.12.3,
  source sha256 `183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd`.
- Guix fetches sources client-side from fixed-output derivations, so a build
  farm's substitute cache may not publish the source store path. A 404 from
  bordeaux for a source path is not evidence that the path is wrong.

## Nix store paths

- The recipe is `sha256(type + ":" + "sha256:<hex>" + ":" + store_dir + ":" +
  name)`, then XOR-fold to 20 bytes, then base32. The **inner hash must include
  the `sha256:` prefix** when passed to `makeStorePath`. Missing that prefix was
  the first bug in the prototype.
- The outer hash-part is 20 bytes, not a 32-byte SHA-256 digest. `Hash` keeps
  full-digest invariants; `compress()` returns raw bytes.
- Flat fixed-output type string: `fixed:out:sha256:<file-hex>:`. Recursive:
  `fixed:out:r:sha256:<nar-hex>:`. Recursive SHA-256 gets type `source` instead.
- `sods hash` on the real GNU hello 2.12.3 tarball prints
  `183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd`, exactly the hash
  declared in Guix's `gnu/packages/base.scm`.
- Validated against a live cache: GNU hello 2.12.3 with store dir `/nix/store`
  is `/nix/store/wj7phsmi7ncidl8k00p489krqss7n9sd-hello-2.12.3.tar.gz`. The
  narinfo is committed at
  `tests/fixtures/nix/hello-2.12.3.tar.gz.narinfo`. With `/sods/store` the same
  input gives `mdlzlj7jrx46s46a2n99lw9rncw68hz5-hello-2.12.3.tar.gz`.
- `cache.nixos.org` serves `.narinfo` at
  `https://cache.nixos.org/<32-char-hash>.narinfo`; it does **not** necessarily
  serve `.drv` files. Do not assume derivation downloads work.
- `CA:` in a narinfo carries the original content hash in Nix base32, e.g.
  `fixed:sha256:183a6rx…`, not the inner `fixed:out:` hash.

## Python

- **f-strings discard `str` subclasses.** CPython's `BUILD_STRING` produces an
  exact `str`, so a context-carrying `str` subclass cannot survive
  `f"{value}"`. This is why `Text.__format__` raises instead of pretending.
  Use `Text / "path"`, `Text + "suffix"`, or `Text.fmt()`.
- **`string.Formatter` in Python 3.15 always calls `convert_field`**, even when
  there is no conversion (`conversion is None`). The override must return the
  value unchanged for `None` and reject only real conversions. Older Pythons
  skipped the call.
- `string.Formatter.format_field` receives the object, not a string. Numeric
  format specs (`03d`) require keeping `int` intact instead of converting to
  `Text` first.
- `dataclass_transform(frozen_default=True)` is required for basedpyright to
  understand the `@record` decorator; without it, generated `__init__` calls
  are reported as taking zero arguments.
- `dataclasses.fields()` is typed to accept a `DataclassInstance`; an `object`
  needs a `cast(Any, value)` (or a protocol) in `canon.py`.
- `PYTHONHASHSEED` changes `set` iteration order. Dict insertion order is
  stable, but canonical serialisation must sort anyway.
- `id()` and `hash()` are not stable across processes; they must never reach a
  derivation.
- Floats have no canonical rendering that is safe across Python versions and
  platforms; they are forbidden in canonical form.

## Tooling

- Environment: Python 3.15.2 from linuxbrew, venv at `.venv`.
- Poetry 2.5.3 was installed into the venv with pip; `poetry install` works and
  uses the in-project venv.
- `blackest` is a Black fork and installs a **`black`** executable; there is no
  `blackest` command. Pre-commit calls `.venv/bin/black --check`.
- basedpyright runs in `standard` mode. `extraPaths = ["src"]` is needed
  because the project uses a `src/` layout.
- import-linter's forbidden contracts **fail if the forbidden module does not
  exist**. Stub packages under `src/sods/` were created so the "core is a leaf"
  contract can run from M0 onward.
- `bwrap` is available at `/usr/bin/bwrap` on this machine.
- Neither Guix nor Nix is installed here. Guix source access is via Codeberg;
  hash oracles are via `cache.nixos.org`.

## Repository

- The working directory started empty except for `.venv`; no git repository was
  initialised at the time M0 was written.
- `.mypy` and `.venv` were pre-existing; do not delete them.
