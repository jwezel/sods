# SODS — Design

**SOftware Distribution System.** A Guix-shaped derivation system implemented in
Python, with Nix's mechanics underneath.

SODS takes Guix's top-level architecture seriously: one language end to end,
records all the way down, a content-addressed store at the bottom, profiles and
generations above it, and eventually a declarative operating system. It takes
Nix's engine equally seriously: a pure evaluator, canonical derivation hashes,
a memoising store, hermetic builds, binary substitutes, and a Merkle DAG.

The difference is the language: package definitions and derivations are values
built by ordinary Python functions, not Scheme.

---

## 1. The one law

> **Evaluation is pure; execution is a separate program.**

Every other design decision follows:

- `store_path(derivation)` is a pure function of the derivation value.
- The store is a **memo table** for that function.
- Structurally equal derivations have equal hashes, so the store itself is the
  hash-consing table.
- The derivation graph is a **Merkle DAG**; a closure is reachability in it.
- Substitution is a remote memo hit. Garbage collection is mark-and-sweep from
  roots. Reproducibility is the statement that the memo entry is correct.
- Value semantics is not a coding style: it is the correctness condition.

A second, weaker law applies to the implementation:

> **Nothing above the store writes to the store.**

Evaluation produces values; the engine interprets them. There is no path from
package code to `open(2)`.

---

## 2. Relationship to Guix and Nix

| Concern | Choice | Why |
|---|---|---|
| Top-level shape | Guix | One language, records, store at the bottom, profiles, later an OS |
| Evaluation | Nix | Pure evaluation, canonical derivation hashing, fixed-output hash-modulo |
| Package language | Python | Values via frozen records; `call_package` via `inspect.signature`; mypy/basedpyright as the bookkeeping |
| Derivation language | Python values | Build steps are immutable `Step` values, not shell strings |
| Store paths | Nix-compatible | Same base32, same type strings, same compression; validated against `cache.nixos.org` |
| On-disk format | SODS-defined | Canonical s-expression, human-diffable; hashes are the contract |
| Store directory | `/sods/store` | Frozen: it is an input to every hash |
| Daemon | Nix/Guix split | Client evaluates; daemon owns the store and builds |
| G-expressions | `Text` + context | Python cannot be hygienic, so context is explicit and typed |
| Macros | Records + build systems | Python has no macro layer; the abstraction layer is the record |

Guix fidelity is kept where it affects reproducibility and user experience.
Full ATerm/Nix-daemon interoperability is not a goal; matching the *hash
algorithm* is, because that gives an external oracle to test against.

---

## 3. Layering

```
sods.core      values, base32, hashing, store paths, canonical form, errors
sods.store     SQLite metadata, NAR, references, closure, GC          (M1)
sods.drv       Derivation, outputs, hash-modulo, .drv I/O             (M2)
sods.engine    Store protocol, build runner, sandbox                 (M3)
sods.daemon    single-user unix-socket store service               (M6)
sods.lang      purity gates, call_package, fixpoints, phases, steps   (M4)
sods.pkgs      package records, origins, build systems, the package set
sods.profile   manifests, generations, transactions, rollback        (M5)
sods.subst     narinfo, signatures, binary caches                    (M5)
sods.system    OperatingSystem records, services, config trees       (M6)
sods.importers PyPI, crates.io, git, and Hackage importers           (M6)
sods.cli       the `sods` command                                    (M0+)
```

`core` is a leaf. `import-linter` enforces that it may not import any other
SODS package; the forbidden contract is part of the pre-commit hook. The other
layers are added to the contract as they appear.

`cli` must remain stdlib-only and must not depend on packages having been
built, because it has to run before SODS itself exists in a profile.

---

## 4. Value model

All records are frozen, slotted dataclasses with structural equality and
hashing:

```python
@record
class Point:
    x: int
    y: int
```

`Map` is an immutable mapping sorted by `(type-name, str(key))`. Keys are
restricted to `str`, `int`, `bytes`, `StorePath`, or `Hash`, each of which has a
unique string form within its type; that makes the order total and keeps
iteration, equality, and hashing independent of insertion order or
`PYTHONHASHSEED`. `Text` keys are rejected because two Texts can share a string
but differ in context. `Lazy` is a memoised thunk with self-reference
detection; it is the basis for `rec { ... }` scopes.

### 4.1 `Text`: strings with provenance

A plain `str` cannot remember which store paths it mentions. That is why Nix
has string context and Guix has lowerable objects. SODS makes the provenance
part of the type:

```python
out = drv["out"]                 # a StorePath
exe = out / "bin" / "hello"      # Text("/sods/store/…/bin/hello",
                                 #      context={out})
args = ["--prefix=" + out]       # context is unioned, never guessed
script = t.fmt("{out}/bin/hello --version", out=out)
```

`Text.__format__` **raises**. This is deliberate: CPython's `BUILD_STRING`
returns an exact `str` and would silently drop a `str` subclass, so f-strings
cannot be made context-preserving. The supported operations are `/` (join), `+`
(concatenate), and `Text.fmt()` (named interpolation). `Text.fmt()` treats the
template as the complete result: the receiver contributes only its context, not
a prefix. `str(text)` is the explicit escape hatch and discards context.

References are not recovered by scanning text later. They are accumulated by
construction, which is the only sound way to do it.

### 4.2 What a value may not contain

- No floats in derivations or canonical output (their formatting is a
  reproducibility hazard).
- No timestamps, host names, user names, PIDs, or object addresses.
- No iteration over `set` in any code path that reaches a hash.
- No `id()` and no `hash()` in package definitions.

---

## 5. Hashing and store paths

### 5.1 Base32

`0123456789abcdfghijklmnpqrsvwxyz`, 5 bits per character, printed
most-significant group last, exactly as Nix and Guix do. 20 bytes become 32
characters; a SHA-256 digest becomes 52.

`decode` rejects non-canonical trailing bits, so two spellings of the same hash
cannot both be valid.

### 5.2 `Hash`

`Hash(algorithm, digest)` is a full digest: SHA-256 is exactly 32 bytes.
Compression for store-path hash parts returns raw bytes, not a `Hash`, because a
20-byte truncated digest is not a SHA-256 digest and pretending otherwise would
weaken the invariant. Renderings:

- `sha256:<hex>` — the form used inside store-path type strings
- Nix base32 — the form used in Guix package sources
- SRI `sha256-<base64>` — the form used by modern Nix

### 5.3 Store-path recipe

Given a type string, a hash, a name, and the store directory:

```
source = type + ":" + hash.render(include_type=True)
         + ":" + store_dir + ":" + name
hash_part = base32(xor_fold(sha256(source), 20))
path = store_dir + "/" + hash_part + "-" + name
```

The type strings are Nix's:

- `text` for `builtins.toFile`, with `:<ref>` annotations
- `source` for recursive-SHA256 fixed outputs, with annotations
- `output:<name>` for derivation outputs
- `output:out` with an inner hash of `fixed:out:<prefix><algo>:<hex>:` for flat
  fixed outputs, where prefix is `r:` for recursive and empty for flat

The store directory participates in the hash. That is why `/sods/store` is
frozen and why the core function takes `store_dir` as an explicit parameter:
tests can compute `/nix/store` paths and compare them with real binary caches
without changing the production constant.

### 5.4 Oracle

`tests/core/test_storepath.py` reads a real narinfo captured from
`cache.nixos.org` and asserts that the same recipe derives its `StorePath`. The
fixture's `CA: fixed:sha256:183a6rx…` is the decoded hash of GNU hello 2.12.3's
tarball, so the test exercises base32, the inner `fixed:out:` string, the type
string, compression, and the final path in one assertion.

This is the only part of the system with an external oracle today, and it is the
part most likely to be wrong by one character. It was validated before the first
line of the store existed.

### 5.5 Fixed-output derivations and hash-modulo

For a fixed-output derivation, the output path is derived from the declared
content hash, not from the derivation hash. The derivation hash used for
input-addressed outputs must therefore blank the output-path field first
(`hashModulo` in Nix). Otherwise the path depends on itself. This is M2 work;
the rule is recorded here so it is not rediscovered by debugging an infinite
regress.

---

## 6. Canonical form

Hashes are taken over canonical bytes, never over `repr` or JSON with
implementation-defined ordering.

```
nil | #t | #f | <integer> | "<escaped UTF-8>" | #bytes:<hex>
( <item>* )
( (<key> <value>)* )            keys sorted by canonical bytes
(hash "<algorithm>" "<hex>")
(<RecordName> (<field> <value>)*)   identity fields, sorted by name
```

`Text` serialises as its string content. Its context is not lost: a derivation
must list every referenced store path in `input_drvs`/`input_srcs`, and the
constructor checks that the context is covered. Canonicality therefore lives in
one place rather than being duplicated into every string.

A record serialises only fields with `compare=True`, so caches and metadata
excluded from equality are also excluded from hashes. Its name is the class's
`canonical_name` string when present, otherwise the qualified class name; a
class defined inside a function is rejected because `<locals>` makes the name
unstable.

Floats, arbitrary objects, and records without a stable canonical name are
errors.

---

## 7. Derivations (M2)

```python
Derivation(
    name: str,
    system: str,
    builder: Text,
    args: tuple[Text, ...] = (),
    env: Map[str, Text] = Map(),
    outputs: tuple[Output, ...] = (Output("out"),),
    input_drvs: Map[StorePath, frozenset[str]] = Map(),   # drv → needed outputs
    input_srcs: frozenset[StorePath] = frozenset(),
    allowed_references: frozenset[StorePath] | None = None,
    substitutable: bool = True,
    timeout: int | None = None,
    cores: int | None = None,
    local_build: bool = False,
    sandbox: bool = True,
    impure_host_toolchain: bool = False,
)
```

`Output` has a name, an `OutputKind`, an optional content hash, and a
`recursive` flag:

- `InputAddressed` — path computed from the derivation hash
- `Fixed(hash)` — path computed from the declared content hash; exactly one
  output, named `out`
- `ContentAddressed` — reserved, rejected for now

`DerivationGraph` computes everything that depends on other derivations:

- `hash(drv)` serialises the hash form: input-addressed output paths are
  masked, and each input derivation is identified by its own hash rather than
  by its `.drv` store path. Input entries are sorted by the replacement hash
  (then by requested output names), and outputs are sorted by name, so neither
  path order nor output declaration order can leak into the hash. This is Nix's
  hash-modulo idea in SODS's canonical form. It removes the input `.drv` paths
  from the hash, but it does **not** make the hash relocatable: store paths in
  the builder, arguments, environment, `input_srcs`, and fixed output paths are
  still part of the input, exactly as in Nix.
- `output_paths(drv)` uses the hash for input-addressed outputs, and the
  declared content hash for fixed outputs.
- `drv_path(drv)` hashes the full form and derives a `text` path named
  `<name>.drv`, with input drv paths, input sources, and declared allowed
  references as references.
- `add(drv)` requires all inputs to be registered, validates requested output
  names, and enforces the context rule: every store path mentioned by a `Text`
  must be an input source or an output of an input derivation. A mention of
  the derivation's own output is rejected until hash rewriting exists. Every
  `allowed_references` entry must be an input source or a requested input
  output; the build engine will enforce the whitelist itself in M3.

The `.drv` full form includes the policy fields (`substitutable`, `timeout`,
`cores`, `local-build`, `sandbox`, `impure-host-toolchain`). The hash form
includes only the build-relevant fields plus `impure-host-toolchain`; policy
changes alter the `.drv` path but not the output paths. `read_drv` parses the
full form; string context is not serialised, so a derivation read back has
empty `Text` contexts. That is the same information loss as a Nix `.drv`: the
context is recoverable from `inputDrvs`/`inputSrcs`, not from the strings.

The derivation hash and output paths are values, so the graph is a pure
memoisation of `hash` and `output_paths`. `write_drv` closes the loop by
registering the `.drv` text through a store and checking that the store's text
path equals the graph's computed path.

C1 is implemented in M4: the GNU phase names must be an ordered subset of the
pinned Guix `%standard-phases` list, and transcribed configure/make flags are
checked. The source metadata C0 comparison is already covered.

---

## 8. The store (M1)

### Layout

```
/sods/store/<hash-part>-<name>       immutable store objects
<state>/db/db.sqlite                 metadata
<state>/gcroots/                     GC roots
<state>/profiles/                    profile generations
<state>/log/sods/                    build logs
```

Single-user default state is `~/.local/var/sods`; the daemon uses `/var/sods`.
The store itself is global because the store directory is hashed.

### Schema

```
ValidPaths(path, hash, nar_hash, nar_size, deriver, registration_time, ultimate)
Refs(referrer, reference)
DerivationOutputs(drv, output, path)
Realisations(drv, output, output_path)
SchemaVersion(version)
Config(key, value)
```

`Config` binds the database to one store directory (`store_dir`). Opening a
database against a different store is an error, not a silent partial view.
`hash` is the 20-byte store-path hash; `nar_hash` is the NAR hash used for
substitution. References are discovered by scanning raw output bytes for the
32-character hash parts of known paths, then checked against
`allowed_references`. Copied sources and fixed outputs reject self-references;
input-addressed build outputs may record a self edge because their path comes
from the derivation hash. The scan must be binary-safe and must not read text
as UTF-8.

### NAR

The NAR format is byte-exact with Nix, which matters because the NAR hash is the
content hash used by substitutes. The format is not the textual one in older
notes:

```
str   = uint64-little-endian length data zero-padding-to-8
nar   = str("nix-archive-1") node
node  = "(" "type" "regular" [ "executable" "" ] "contents" str ")"
      | "(" "type" "directory" entry* ")"
      | "(" "type" "symlink" "target" str ")"
entry = "entry" "(" "name" str "node" node ")"
```

Only regular files, directories, and symlinks are representable; FIFOs, sockets,
and devices are rejected. Directory entries are sorted by raw name bytes and
must be unique; `NarDirectory` canonicalises on construction, so an unsorted
archive that is parsed and re-serialised becomes canonical. Timestamps,
ownership, and group names are absent by construction. Restoration materialises
the tree and then makes store objects read-only (`0555`/`0444`, `0555` for
executables).

This implementation is validated byte-for-byte against the NAR that
`cache.nixos.org` serves for the GNU hello tarball: same bytes, same `NarSize`,
same `NarHash`.

### Store operations

- `add_text_to_store(name, text, references=...)` hashes the file contents,
  derives a `text` path, writes the file read-only, and registers it. References
  are explicit; a `Text` value contributes its context.
- `add_path_to_store(name, source, recursive=True, references=None)` dumps the
  source to a NAR, hashes it, derives a `source` path, stages the tree under a
  temporary directory in the store, scans it for references, renames it into
  place, makes it read-only, and registers it. If `references` is omitted, the
  source is scanned for known store paths.
- `recursive=False` is only for regular files and produces a flat fixed-output
  path (`fixed:out:sha256:...`), which cannot carry references.
- Registration is idempotent for an already-valid path. A path that exists on
  disk but is not registered raises `PathCollision`; it is never overwritten.
- Copied sources and fixed outputs reject self-references. Input-addressed build
  outputs may self-reference; the engine records a self edge because the path is
  already determined by the derivation hash.
- `verify` re-dumps every valid path and compares NAR hash and size with the
  database, and checks that every reference is valid.
- `collect_garbage(roots, collect_all=False)` marks the closure of the roots and
  deletes everything else, filesystem first and database row second. Read-only
  trees are made writable before removal. An empty root set is refused unless
  `collect_all=True` is explicit; `sods store gc` requires `--root` or `--all`.

`repair` is deferred to M5, where substitutes make it meaningful (a corrupt path
can be re-fetched). Without substitutes, the only possible repair is deletion.

### GC

Roots are: profile generations, `result` symlinks, explicit `gcroots/`, live
builds, and temporary roots held by a client. Mark from roots, sweep the rest,
remove DB rows in the same transaction. Generations and `--delete-older-than`
are policy above the collector.

Before profiles exist, an empty root set is not treated as “delete
everything”. `collect_all=True` (CLI: `--all`) is required for that, so a bare
`sods store gc` cannot wipe the store.

---

## 9. Build engine and sandbox (M3)

`Store` is a protocol with two implementations:

- `LocalStore` — in-process, for tests and single-user development
- `DaemonStore` — unix socket, added in M6

The build runner:

1. recursively builds input derivations, checks that every input output and
   source is valid, and writes each derivation's `.drv` into the store;
2. creates a host build directory and binds it at `/mnt` inside the sandbox.
   The path is deliberately constant: GCC embeds the compilation directory in
   debug info, and a random build path makes outputs irreproducible;
3. stages outputs in `<store>/.sods-output-<uuid>/<name>` and binds each staging
   directory over its final store path. The final path must exist as a
   placeholder before bubblewrap can mount over it;
4. runs the builder under bubblewrap with `--unshare-all`, `--die-with-parent`,
   `/proc`, `/dev`, a cleared environment, and an explicit `--setenv` for each
   variable;
5. sets the derivation environment, output variables, `SOURCE_DATE_EPOCH=1`,
   `TZ=UTC`, `LC_ALL=C`, `LANG=C`, `HOME=/mnt`, `TMPDIR=/mnt/tmp`,
   `NIX_BUILD_TOP=/mnt`, `PWD=/mnt`, and a host `PATH` only for the host bridge;
6. captures the log and fails the build on a non-zero status;
7. renames staged outputs into place, scans references, rejects undeclared
   store references, enforces `allowed_references`, and registers all outputs
   in one transaction;
8. for `--check`, rebuilds into staging mounted over the existing outputs and
   compares NAR hash and size without registering anything.

The declared-reference set is the input sources, the requested input outputs,
and the derivation's own outputs. An output that mentions any other store path
fails the build; `allowed_references` is an additional whitelist on top.

Input-addressed build outputs may reference themselves: their path comes from
the derivation hash, not from their content, so no hash rewriting is needed.
Copied sources and fixed outputs still reject self-references. Multi-output
registration is transactional, so sibling output references work. `verify`
also checks that every recorded `deriver` is a valid store path.

Sandbox implementations:

- `BwrapSandbox` — implemented. A host-toolchain bridge exposes only `/usr`,
  `/etc`, and the standard `/bin`, `/sbin`, `/lib`, `/lib64` symlinks;
  `/home`, `/root`, `/var`, the host `/tmp`, and the rest of the host stay
  invisible. The store is mounted read-only and output placeholders are
  bind-mounted writable.
- `NamespaceSandbox` — future, for systems without bubblewrap.
- `NullSandbox` — explicitly unsupported; it refuses to build rather than
  pretending to be a sandbox.

Network is unshared for every current build. Substitute fetching will get its
own fixed-output path in M5.

### Known M3 limits

- The store is mounted whole and read-only, so a build can still read store
  paths outside its declared inputs. The reference scan rejects using them, but
  a minimal input-only store view is M6.
- `impure_host_toolchain` requires `substitutable=False`; the engine enforces
  that. A pure build expects a builder inside the store.
- Outputs are staged as directories. File outputs need a placeholder of the
  right type and are deferred to M6.
- `--check` compares NAR hashes and sizes, not reference sets.
- There is no build-user separation, cgroup limit, or remote builder yet.
- `cores`, `sandbox`, and `local_build` are recorded but not yet honoured.

### Daemon and DaemonStore (M6)

`sods daemon` serves a `LocalStore` over a Unix socket.  The socket directory is
created `0700`; when `--socket-group GROUP` is given and the directory is new, it
is created `0750` and owned by that group, and the socket is `0660`.  An
existing socket directory that is not group-traversable is refused rather than
silently producing an unreachable socket.  The socket should live in a shared
location such as `/run/sods`, not under a private home directory.  Each
connection carries one JSON request and one JSON response and runs in its own
worker thread; a connection cap bounds the thread count.  Store calls are
serialised per operation with a lock, so queries can run between the store
calls of a build.  Builds are serialised by a build lock and exclude GC; a
second build waits rather than corrupting the store.

Peers are identified with `SO_PEERCRED`.  The default policy allows only the
daemon's own UID; `--allow-uid` and `--allow-group` add trusted users or primary
and supplementary groups, and `--no-same-user` removes the implicit self-allow.
A denied peer receives `permission denied` and no request is dispatched.
Garbage collection requires an admin identity: the same user is admin by
default, and `--admin-uid`/`--admin-group` extend that list.  Other allowed
peers can query, add, and build.  This uses Linux peer credentials; the daemon
remains Linux-only.

Builds run in the daemon.  The client registers every derivation in the graph,
then sends a `build` request for the top `.drv`; the daemon reloads the graph
from its store and runs `BuildEngine` there.  `DaemonStore.build()` exposes the
operation, and `sods build`, `install`, `upgrade`, and `system build` use it
when a daemon is selected, so a multi-user store is not built by clients.
`--build-user NAME:UID:GID` (repeatable, round-robin) runs each build as an
unprivileged user; this requires a root daemon, and the engine hands the build
and staging trees to that user and recursively returns the output tree to the
daemon without following symlinks.  Without build users the daemon's own
unprivileged user runs the sandbox.  Deployment is manual: create a dedicated
user and group, put the socket in a shared directory such as `/run/sods`, let
the daemon own the store, and add clients to the socket group.

The daemon sets `umask 022` so store paths stay world-readable.  Clients read
the store directly and write only through the socket; the SQLite database is
created `0600` and stays private to the daemon.  A client adding a path uploads
its NAR (or flat file bytes) as a binary stream with a bounded
`--max-upload-bytes`; the daemon never opens a client-named host path, so a root
daemon cannot be used to read arbitrary files.  `register_paths` is not
available over the daemon: builds run in the daemon and the operation only
existed for client-side builds.  `sods substitute --daemon` is rejected for now:
restoration needs a daemon-side trust model, so substitution runs as the store
owner.  A build holds the build lock, so builds run one at a time and GC waits
for them; other store queries continue in parallel.

A connection has a read timeout, so a client that sends a partial request cannot
stall the accept loop.  Requests must decode to a JSON object; a malformed body,
a missing key, or an unexpected error in an operation produces an error response
and leaves the daemon running.  `bind()` is separate from `serve_forever()` so
the CLI announces the socket only after binding succeeds.  Binding refuses a
live daemon, removes a dead socket, and refuses a symlink or non-socket path;
`shutdown` only unlinks the socket inode it created.

SQLite's cross-thread check stays enabled by default for ordinary stores.  The
daemon serves requests in worker threads, so its store is opened with
`cross_thread=True` and every operation goes through `LockedStore`.

`DaemonStore` implements the `Store` protocol over the socket, including
`build`; `register_paths` is rejected by the server.  Source paths and output
paths are assumed to be on the same host; remote builders need a transport that
moves NARs, not just paths.  Client calls use a short timeout for queries, a
longer operation timeout for path addition, verification, and GC, and a build
timeout for `build`.

`sods build`, `sods store`, the package-manager commands, and `sods system
build` accept `--daemon` (the default socket) or `--daemon-socket SOCKET`.
With either, every store API call goes through `DaemonStore`; `--db` is
rejected and an explicit `--store-dir` must match the daemon's store.  Profile
and state paths stay local, and `list-generations`/`roll-back` never need the
daemon.  Substitute restores still write on the client's filesystem, so the
daemon is single-host until a NAR transport exists.

The server operations are: store directory, limits, validity, path info, all
paths, text/path addition with streamed NARs, NAR export/import,
references/referrers, closure, verify, build, and GC.

### NAR transport and the remote-build foundation

`Store.export_nar(path)` returns the NAR of a valid path; `Store.import_nar(path,
nar, references, deriver=None)` restores a NAR at an existing store path and
registers it.  Unlike `add_nar_to_store`, import preserves the path, because
build outputs are input-addressed.  The daemon sends an export as a JSON header
(metadata plus byte count) followed by the raw NAR, and accepts an import as a
streamed upload; `DaemonStore` exposes both.

`sods copy --from-socket SOCKET PATHS...` walks each path's references,
dependencies first, exports from the daemon, and imports into the local store.
The source and target must use the same store directory, since store paths
embed it.  This is the NAR/derivation transport half of remote builders.

`sods builder --stdio` serves the same protocol on stdin/stdout, and
`CommandStore` drives a long-lived child process such as
`ssh host sods builder --stdio`.  `sods build --builder-command CMD` and
`sods copy --from-command CMD` use that transport; a remote build followed by
a copy is:

```
sods build --builder-command 'ssh host sods builder --stdio' PACKAGE
sods copy  --from-command 'ssh host sods builder --stdio' /sods/store/OUTPUT
```

This is the SSH transport.  The optional TLS listener (`sods daemon
--tcp-listen HOST:PORT --tls-cert FILE --tls-key FILE --tls-token-file
FILE`) authenticates each connection with a pre-shared token and reuses the
same JSON frames.  `--daemon-tls HOST:PORT --daemon-token-file FILE` connects
a `DaemonStore` over TLS; authenticated clients act as the daemon's user.

---

## 10. The language layer (M4)

### Packages are records

```python
hello = package(
    name="hello",
    version="2.12.3",
    source=origin(
        "hello-2.12.3.tar.gz",
        "183a6rxnhixiyykd7qis0y9g9cfqhpkk872a245y3zl28can0pqd",
        url="https://ftp.gnu.org/gnu/hello/hello-2.12.3.tar.gz",
    ),
    build_system=gnu_build_system,
    synopsis="Example GNU package",
    license="GPL-3.0-or-later",
)
```

`Package` carries the source origin, build system, phase override, configure
and make flags, inputs, native inputs, outputs, environment, and metadata.  It
is a frozen value: no file is opened while a package module is imported.

`impure_host_toolchain` defaults to `False`. The M4 conversions opt in
explicitly. A pure package currently has no builder model, so `PackagePlan`
rejects it rather than silently running the host `/bin/sh`.

Variation is value-level:

```python
hello_minimal = hello.override(configure_flags=(Text("--disable-nls"),))
hello_rewritten = hello.override_attrs(
    lambda attrs: {**attrs, "synopsis": "rewritten"}
)
```

`override_attrs` is Nix's strongest idiom: a function of the whole attribute
set.  Basedpyright checks the resulting fields.

### `call_package`

```python
def hello(world: Package, bash: Package, gcc: Package) -> Package: ...

hello = call_package(hello, scope)
```

The signature is the dependency declaration; `inspect.signature` fills it from
the scope.  `package_scope` builds the name→package map.

### Phases and steps

`Phases` is an immutable sequence of uniquely named `Phase` values:

```python
phases = (
    gnu_build_system.phases
    .replace("configure", (Shell(Text("./configure --prefix=\"$out\"")),))
    .skip("check")
    .before("install", Phase("document", (Shell(Text("make doc")),)))
)
```

`skip` keeps the phase name but removes its steps, so phase-name contracts stay
stable while the build skips the work.  `Shell`, `Run`, and `Copy` are value
steps; `Run` takes a program and argv as `Text`, `Copy` copies files or trees.
Build systems render these values to a shell script and carry their references.

### Planning is effectful

`PackagePlan` lives in `sods.lang.plan`, above the package layer.  It:

1. resolves `inputs`/`native_inputs` recursively into derivations;
2. fetches and verifies source origins into fixed-output store paths;
3. renders phases into a builder script and sets `src`,
   `SODS_SOURCE_KIND`, `SODS_CONFIGURE_FLAGS`, and `SODS_MAKE_FLAGS`;
4. builds a `Derivation` and registers it in the graph.

The split is deliberate: package modules are pure, while planning is the
capability-bearing edge that talks to the store and the network.

### Purity and hash-seed checks

`check_package_modules()` parses every package definition module and rejects
forbidden imports and calls (`os`, `subprocess`, `urllib`, `sys`, `importlib`,
`open`, `exec`, `eval`, `id`, `hash`, IO-shaped attribute calls, and imports of
the store/engine/language layers).  A hash-seed test imports the package set
under several `PYTHONHASHSEED` values and compares its canonical bytes.

### Not yet

- `fix` / `rec_scope` and recursive package sets.
- `Substitute`, `PatchShebang`, `Mkdir`, and `Chdir` steps.
- Full Guix `%standard-phases` parity; C1 checks an ordered subset plus
  transcribed flags, not every Guix phase implementation.
- Version constraints and virtual packages.


---

## 11. Packages, origins, build systems

- **Origin**: `url-fetch`, `git-fetch`, and `local` (for tests).  An origin
  carries its store name, content hash, recursive/directory flag, URL, and git
  commit.  Fetching and verification happen in `PackagePlan.ensure_origin`.
  Origins are reference-free; a recursive source that mentions a store path is
  rejected rather than silently given a different path.  Patches, snippets,
  and `mirror://` expansion are not implemented yet.
- **Build systems as values**: `trivial`, `copy`, `gnu`, `pyproject`, `cmake`.
  Each carries default phases and default configure/make flags.  zlib replaces
  the configure phase and skips check; sqlite transcribes Guix's CFLAGS.
- **Dependency fields**: `inputs` and `native_inputs`.  `propagated_inputs` and
  `check_inputs` are reserved.
- **Outputs**: `out` by default; multiple outputs are ordinary values.
- **Conversions**: `bash`, `bc`, `bison`, `bzip2`, `coreutils`, `diffutils`,
  `ed`, `file`, `findutils`, `flex`, `gawk`, `grep`, `gzip`, `hello`,
  `lzip`, `m4`, `make`, `ncurses`, `patch`, `readline`, `sed`, `tar`,
  `which`, `xz`, `zlib`, `zstd`, and `sqlite` pass C0, C1, and C3s with
  the host-toolchain bridge.
  `python-attrs` passes C0/C1; its C3s build needs a host Python with
  pip/build backends and is deferred.

Conversion from Guix keeps the same field names where they exist, so a reviewer
can compare the two definitions side by side.

---

## 12. Profiles, generations, substitutes (M5)

### Profiles

A profile is a symlink to a generation link, which points at a store object:

```
<state>/profiles/default       -> default-3-link
<state>/profiles/default-3-link -> /sods/store/…-profile-default
```

The generation store object contains a `manifest.json` and a symlink farm over
the package outputs: `bin`, `share`, `lib`, and the other top-level entries are
merged, first package wins on collision.  The profile store object is a
reference-scanned `source` path, so its references are the package outputs and
the paths inside the manifest.

`Manifest` is a value: package name, version, and realised output paths.  It
serialises deterministically and is the source of truth for a generation.
Switching generations creates a temporary symlink and `os.replace`s it over the
profile link; rollback switches to the previous numbered link.  Generation
links are GC roots, so old generations keep their packages until the links are
removed.

Generation targets are absolute store paths, so the manager infers the store
directory from each link instead of trusting the one it was constructed with.
That lets `list-generations` and `roll-back` work without opening the store or
contacting a daemon.  Adding a generation from a different store is rejected:
one profile cannot mix stores.  A corrupt generation link is reported with the
link name and target rather than aborting every profile operation.

File-versus-directory collisions are first-wins: an existing file symlink
shadows a later directory, and a later file never replaces a directory.  A
non-directory that cannot be merged raises `ProfileError` instead of leaking
`FileExistsError`.

`delete-generations` removes selected generation links, or keeps the current
generation plus the N most recent others with `--keep N`.  It refuses to delete
the current generation; the store objects become collectable at the next `gc`.

`sods install`, `remove`, and `upgrade` build or reuse the requested packages,
update the manifest, create a new generation, and switch only after every build
succeeded.  `remove` does not rebuild anything; `upgrade` re-plans every
manifest entry against the current package set.

### Substitutes

`NarInfo` models the narinfo fields (`StorePath`, `URL`, `Compression`,
`NarHash`, `NarSize`, `References`, `Deriver`, `Sig`, `CA`, plus the file hash
and size).  Signatures are Ed25519 over the Nix fingerprint:

```
1;<store-path>;<nar-hash>;<nar-size>;<comma-separated-references>
```

`ed25519.py` is a pure-Python RFC 8032 implementation with the standard test
vector.  It rejects non-canonical point encodings (`y >= p`, or the identity
with the sign bit set).  It is not constant-time; it protects cache metadata,
not local secrets.

`LocalBinaryCache` writes uncompressed NARs and signed narinfo files.
`Substituter` fetches a narinfo, verifies the store path and signature,
downloads the NAR, checks file and NAR hashes, restores it, and registers it.
References are fetched recursively before the dependent path is restored; a
cycle is rejected.  A trusted key is required by default; `--allow-unsigned`
is an explicit opt-in for local caches. Signature failures are not swallowed by
the multi-cache fallback.

`sods install` and `upgrade` accept `--substitute-url`/`--substitute-urls`,
`--public-key`, and `--allow-unsigned`: each missing output is substituted
before building, so a cache hit skips the build.  A signature failure aborts;
a missing substitute falls back to building.  Substitution with `--daemon` is
rejected because it would write into the store from the client.

`sods cache keygen` writes a `0600` Ed25519 seed and a `name:base64` public key;
`sods cache add --cache DIR --key FILE PATHS...` publishes signed narinfos and
NARs, or an unsigned cache when `--key` is omitted.  This is the key-management
half of operating a binary cache.

`gc_roots` uses the profile manager's own state directory for `gcroots/`, not
the process default. `sods gc --all` removes generation links and the profile
symlink before collecting, so it cannot leave a profile pointing at deleted
paths.

### Commands

Implemented: `install`, `remove`, `upgrade`, `list-generations`, `roll-back`,
`delete-generations`, `gc`, `size`, `graph`, `describe`, `substitute`,
`shell`, and `repl`.

`sods shell` starts the current profile's shell (or `--command CMD`) with the
profile's `bin`, `share`, library, and data paths first; `sods repl` runs a
Python REPL with `sods` and the package set in scope, or `--command CODE`.  The
environment prepends the profile to the host search paths rather than hiding
the host toolchain.

### Bootstrap seed (M6)

`sods bootstrap` manages five pinned tarballs copied from Guix's
`gnu/packages/bootstrap.scm` at commit
`9c91d4c7849d4436b08ac07b28ad185cbd53575c`: static binaries,
Linux-libre headers, binutils 2.23.2, glibc 2.18, and GCC 4.8.2.  `list` prints
the table; `fetch` stores the tarballs as fixed outputs; `seed` writes
`seed.json` and downloads the tarballs into a directory; `verify` re-hashes the
store copies or a seed directory; `unpack` extracts one tarball.

The tarballs are the seed; they are not rebuilt from source.  The
`sods.pkgs.bootstrap` packages unpack them with the seeded `bash`/`tar`/`xz`,
rewrite the glibc linker scripts that point at Guix's `/nix/store`
placeholders, and wrap GCC with the glibc include path, library path, rpath,
and dynamic linker.  `bootstrap-binaries` is the only impure extraction step;
every later package is a pure build whose `bash` is the seeded one.  The next
stages are ordinary packages from source: gcc-4.9, gcc-5, gcc-7, gcc-10,
gcc-12, binutils, glibc, make, the userland, and Python.

The first source-built tool is GNU Make 4.4.1.  It is a pure build: the
sandbox provides `/bin/sh` and `/bin/bash` as symlinks to the seeded bash
(`SODS_SHELL`), so autoconf's `#!/bin/sh` scripts and make's default
`SHELL=/bin/sh` work without a host shell.  Make is configured with
`--without-guile --disable-nls --disable-dependency-tracking`, bootstrapped by
`./build.sh`, and installed with `./make install`.

GCC 4.9.4 is the first compiler built from source.  It uses a merged
`bootstrap-sysroot` package (glibc headers plus Linux-libre headers, and the
glibc libraries), `CXXFLAGS=-fpermissive` for its C++ build generators, and
`CFLAGS_FOR_TARGET` with `-B`/`-L` for the target sysroot.  The bootstrap
binutils 2.23.2 cannot use `--sysroot`, so the target is configured with an
absolute native header directory instead.  A small `sods-build-utils`
package supplies the `cmp` that GCC install scripts expect.

GCC 5.5.0 is built with gcc-4.9 as the C compiler and the bootstrap g++
4.8.2 for the C++ host generators.  Its `libcc1` would need a C++ compiler
whose exception specifications match the bootstrap glibc headers, so the
build uses `make all-gcc all-target-libgcc` and installs only those targets.
gcc-5 is also built with C++ so it provides g++ 5.5 and libstdc++.

GCC 7.5.0 is built with gcc-5 and g++ 5.5.  g++ 5 accepts the glibc 2.18
headers that g++ 4.8 rejects with exception-specifier conflicts.  The gcc-5
static `libstdc++.a` is incomplete in this bootstrap, so gcc-7 strips
`-static-libstdc++` from the generated Makefile and links the host tools
against the shared libstdc++.

GCC 10.5.0 is built with gcc-7 as the C compiler and g++ 5.5 as the C++
host compiler.  It uses the same dynamic-libstdc++ workaround and builds
only `all-gcc` and `all-target-libgcc`.

GCC 12.5.0 is built with gcc-10 as the C compiler and g++ 5.5 as the C++
host compiler, using the same dynamic-libstdc++ and target-only setup.

Python 3.11.9 is built with gcc-12, `--with-ensurepip=no`, and
`--disable-test-modules`.  The bootstrap glibc tarball lacks
`libpthread_nonshared.a`, so the glibc package now creates an empty archive
that satisfies the `libpthread.so` linker script.

The seed also pins Guix's static `bash`, `mkdir`, `tar`, and `xz`
executables.  They are fixed outputs of their own, and `bootstrap-binaries`
is extracted by the seeded bash with the seeded xz/tar; no host toolchain
or host tar is involved.

The former hex0…hex52 ladder has been removed; it is preserved at the
`hex-ladder-final` tag.

---

### Declarative system (M6)

`OperatingSystem` is a value: hostname, timezone, locale, packages, and
services.  `system_store_path()` writes `/etc/hostname`, `/etc/timezone`,
`/etc/locale.conf`, `/etc/os-release`, the package manifest, and the service
descriptions into a store object.  It refuses a manifest whose package names or
versions do not match `OperatingSystem.packages`, so the system value and its
realised outputs cannot drift apart.  `sods system build CONFIG.py` evaluates a
Python config defining `OS = OperatingSystem(...)`, builds the packages, writes
a `gcroots/system-<hostname>` link, and prints the configuration store path.
`sods system image --kernel FILE --rootfs DIR --output DIR` assembles a
rootfs, a deterministic newc `initrd.cpio.gz`, and a GRUB `sods.iso` from a
kernel image and a source-built rootfs tree.  The `/init` script is a small
service manager: it reads `enabled|name|command` lines from
`/etc/sods/services` (`enabled|name|restart|command`), starts each enabled
command with `/bin/sh -c`, announces `SODS_SERVICE_STARTED <name>`, reports
`SODS_SERVICES_OK`, and then reaps children.  A service with `restart=1`
runs in a loop with a one-second delay.  `Service.requires` dependencies are
validated and written in topological order, so the file order is the start
order.  With no enabled services it falls back to an interactive shell.
`system image --config DIR` merges a `sods system build` tree (its `etc`)
over the assembled rootfs; `--os CONFIG.py` builds that tree first, so the
declarative hostname and service list reach the initrd in one command.
`--userland DIR` (repeatable) overlays a converted package output on the
seeded rootfs: `bin` and `sbin` entries are copied (symlinks preserved),
`ldd` supplies the shared-library closure, and each library is installed
under its requested SONAME in both `/usr/lib` and `/usr/lib64`, with
`/lib -> usr/lib`.  An absolute interpreter line keeps the path the binary
names, not the host loader that `ldd` resolves for its own use; that was
the difference between booting the host loader by mistake and using the
source-built loader.  `tools/build_seed_userland.py` plans the same
recipes with the seed gcc and its bootstrap-glibc sysroot, exposing the
seed store read-only to the sandbox; bash, sed, grep, and tar are built
that way (grep and tar skip their upstream suites, which assume a newer
glibc).  The resulting image boots that userland as `/bin/sh` under the C
init with the default QEMU CPU and no host libc.
`--init FILE` replaces the shell `/init` with a supplied binary.  The
freestanding `src/sods/init.c` is compiled with the source-built gcc-12,
aligns its own stack, reads `/etc/sods/services`, and forks `/bin/sh -c`
for each enabled command.  A `restart=1` service gets a supervisor child
that loops the command with a one-second `nanosleep`.  The test boots a
restarting service under QEMU and checks repeated output plus
`SODS_C_SERVICES_DONE`.  It exports `PATH=/bin` to `/bin/sh -c`, so
converted coreutils are found without a host PATH.  The converted-userland
test adds `SODS_TEST_USERLAND` (colon-separated package outputs) and boots
with `-cpu max`, because the host glibc/loader is built for a newer x86-64
ISA than QEMU's default CPU.
The GRUB ISO path is also booted under QEMU, not just assembled.  `linux`
builds a 6.6.30 `bzImage` with gcc-12; the
kernel Kconfig toolchain and objtool currently come from the host.  The
assembler and linker are source-built binutils 2.42; bison, flex, bc,
findutils, zlib, and libelf are also source-built packages.  The image boots
under QEMU and `/init` prints `SODS_BOOT_OK`; the test is gated on
`SODS_TEST_KERNEL` and `SODS_TEST_ROOTFS`.
Python config defining `OS = OperatingSystem(...)`, builds the packages, writes
a `gcroots/system-<hostname>` link, and prints the configuration store path.
The GC root is replaced atomically, so rebuilding keeps the new configuration
and lets the previous one be collected.

This is a configuration tree; `sods system image --os` combines it with a
rootfs, kernel, and initrd.  A bootloader-managed `/run/current-system` and
service dependency ordering remain future work.

### Importers (M6)

`sods import` supports four sources and emits either a Python `package(...)`
definition or a JSON view:

- **PyPI** (`pypi PROJECT`) selects an sdist (never a wheel) and uses the index
  `digests.sha256` as a flat `url-fetch` origin.  Metadata falls back from
  `home_page`/`license` to `project_urls` and
  `license_expression`/classifiers.
- **crates.io** (`crates NAME`) selects `max_stable_version`, uses the release
  checksum, and emits a `cargo-build-system` package.
- **git** (`git URL [--rev REV]`) clones the repository, checks out the
  revision, removes `.git`, NAR-hashes the tree, and emits a `git-fetch` origin
  with the full commit and a `copy-build-system` package.
- **Hackage** (`hackage NAME`) reads `preferred.json`, downloads the tarball to
  hash it, and emits a `haskell-build-system` package.

The metadata functions are pure where possible; `--index-url` makes every
index importer testable against a local `file://` tree.  Importers do not
resolve upstream dependencies, and the cargo/Haskell packages rely on the host
toolchain rather than vendored dependencies.

---

## 13. Purity enforcement

Python is impure, so purity is a gate, not a promise.

1. **Layer contract** (`import-linter`): `core` imports nothing from SODS.
2. **AST policy** for `sods.pkgs.*` (M4): reject `open`, `exec`, `eval`, `os`,
   `subprocess`, `socket`, `time`, `random`, `id`, `hash`, `global`, set
   iteration, and float formatting in derivations.
3. **Audit-hook test**: evaluate core functions with `sys.addaudithook` denying
   `open`, `socket.*`, `subprocess.Popen`, and `os.system`. The M0 test does this
   in a subprocess so the hook cannot leak into the rest of the suite.
4. **Hash-seed sweep**: evaluate the package set under two `PYTHONHASHSEED`
   values and diff the derivations. Added when there is a package set.

The AST policy is not a sandbox. It is a build-time check on the evaluator's
own source tree; the real security boundary is the build sandbox.

---

## 14. Verification ladder and Guix conversion

Every converted package carries a conformance level:

| Level | Claim | Oracle |
|---|---|---|
| C0 metadata | name, version, source hash, inputs match Guix | pinned Guix source snapshot |
| C1 shape | same phases, order, configure flags, output names | pinned `gnu-build-system.scm` |
| C2 behavioral | builds, upstream tests pass, binaries run | the build |
| C3s reproducible | two SODS builds give identical NAR hashes | `--check` |
| C4 Guix-identical | same NAR hash as Guix | full bootstrap; M6, may never be reachable |

C0–C1 are checked without building anything, which is the point: the design can
be validated while the build engine is still being written. C2 requires M3,
C3s requires a deterministic engine, C4 requires the bootstrap chain.

`sods c4 compare --package NAME --path SODS_PATH` builds the package with
Guix, hashes its recursive NAR with `guix hash -r --format=nix-base32`, and
compares that with the SODS `dump_path` hash.  `--output NAME` selects a named
output such as `static` or `debug`.  (`guix archive --export` is not used
because its stream carries an eight-byte count and a trailing signature.)

The GNU build-system conversion now mirrors Guix's post-install phases:
ELF/ar stripping, a dynamic linker cache, licence installation under
`share/doc`, documentation compression (gzip for Info and man pages, or
zstd for man pages when a package declares a zstd input),
`share/info/dir` removal, and declared static outputs.  With those in place the
`bash`, `bc`, `bison`, `bzip2`, `coreutils`, `diffutils`, `ed`, `file`,
`findutils`, `flex`, `gawk`, `grep`, `gzip`, `hello`, `lzip`, `m4`, `make`,
`patch`, `readline`, `sed`, `tar`, `which`, `xz`, `zlib`, and `sqlite`
trees match Guix except for their binaries, generated scripts, and the
store prefix recorded in `.pc` and `.la` files.

Named outputs were also measured: the `static` outputs of `zlib`,
`sqlite`, `xz`, and `bzip2` all differ for the same prefix/toolchain reasons
after using `--output static`.  The starter set (`bzip2`, `coreutils`,
`diffutils`, `ed`, `file`, `findutils`, `gawk`, `grep`, `gzip`, `hello`,
`lzip`, `make`, `patch`, `sed`, `tar`, `which`, `xz`, `zlib`, `zstd`,
`sqlite`) was
measured against the
pinned commit; none are equal.  The
remaining differences come from the host toolchain and the `/tmp/sods-c4-store`
root: executables keep the host interpreter and build id, and path-recording
files carry another prefix.

C4 therefore has two halves.  The first is the store layout: the derivation
hash and the path it produces.  SODS's `make_store_path` already matches Guix
(`:sha256:`, XOR-fold into 20 bytes), and `sods drv guix FILE` now reproduces
Guix's derivation hash over a real ATerm `.drv`: it masks the derivation's own
output paths and output-valued environment entries, replaces input derivations
with their hashes, hashes fixed outputs as
`fixed:out:[r:]<algo>:<hash>:<path>`, preserves argument order, and sorts
environment keys, sources, inputs, and outputs.  Real single-output,
multi-output, and fixed-output derivations verify against their declared
paths.

The second half is emission.  `sods drv guix --emit` re-serialises a parsed
derivation to byte-identical ATerm, and `--json` exposes its fields.  The
remaining content gap is concrete: Guix's `hello` uses a Guile 3.0.9 builder,
six arguments, two env keys, twenty-three input derivations, and two sources,
while SODS uses `/bin/sh`, a phase script, SODS_* variables, and no input
derivations.  Reproducing Guix's builder needs Guile, which the seed excludes,
plus the full bootstrap closure and Guix's compiled module-import files.  Strict
C4 for GNU-build-system packages is therefore unreachable under the no-Guile
constraint until that decision changes.  A network test
(`tests/network/test_c4_guix.py`) repeats a real `zlib` comparison whenever
Guix is installed.

Starter set: `hello` (GNU build system), `zlib` (C library, no deps), `sqlite`
(configure quirks), `python-attrs` (pyproject, pure Python).  The set has
grown with `gzip` 1.14 (tests disabled, configure variable, absolute
`gunzip`), `sed` 4.9 (upstream tests via Perl), and `grep` 3.11 (pcre2,
`--enable-perl-regexp`, an inline timing-test patch, and absolute
`egrep`/`fgrep`), `diffutils` 3.12 (upstream tests), `xz` 5.4.5 (upstream tests and a
`static` output for `liblzma.a`), `which` 2.21 (upstream tests), and
`findutils` 4.10.0 (a localstatedir patch and `--localstatedir=/var`), and
`tar` 1.35 (two upstream patches, absolute bash shell, and `--disable-acl`
for the host header), `lzip` 1.25, `ed` 1.21 (with lzip as a real input and
`.tar.lz` unpacking), and `patch` 2.8 (with ed as a real input), and `bzip2` 1.0.8 (custom shared-lib and static-output phases), and `make`
4.4.1 (built without Guile; the impure-dirs patch is omitted for the host
bridge), and `file` 5.46, and `coreutils` 9.1 (with host-bridge skips for group/ownership tests), and
`gawk` 5.3.0 (GCC 14 pointer-cast workaround; charset tests skip without
the full locale set), and `bash` 5.2.37 (37 hash-pinned patches vendored; GNU89 mode for the GCC 14
build helpers; tests disabled as in Guix), and `bison` 3.8.2 (gnulib compatibility defines; upstream tests), and `flex`
2.6.4 (host bison/m4; upstream tests), and `m4` 1.4.19 (GNU17 mode for the GCC 16 gnulib attribute change; one signal
test disabled as in Guix), The first pure conversion is `hello`: its builder is the static seed bash,
its compiler/make/binutils/headers are store inputs, and it links the stage-2
glibc 2.41 without the host toolchain.  The stage-2 chain builds pure m4,
bison, findutils, Linux 6.6 headers, and glibc with the seed compiler; a
The full stage-2 GCC 12.5 is built by the seed chain, and a small
`cc-glibc` driver supplies the target rpath/interpreter.  Binutils 2.42 and
glibc 2.41 are then rebuilt by that compiler; coreutils 9.1 is the first
pure base-runtime package.  `bc` 1.07.1 (the kernel-tool version, with the converted ed as its libmath
post-processor), `ncurses` 6.2.20210619 (wide-character libraries and
compatibility links), `readline` 8.2.13 (13 vendored patches; bash now
links the store readline and ncurses instead of the host libraries), and
`zstd` 1.5.7 (three outputs, upstream tests, used by the documentation
phase only when a package declares it as an input; otherwise man pages use
gzip).  `tar` is the first package to declare that input, so its man page
is compressed by the converted zstd.

Pinned Guix commit: `9c91d4c7849d4436b08ac07b28ad185cbd53575c`.

---

## 15. Determinism rules

- Canonical maps, sorted record fields, sorted references.
- No floats, timestamps, host names, user names, PIDs, addresses.
- `SOURCE_DATE_EPOCH` is set by the engine, not read from the host.
- `TZ=UTC`, `LC_ALL=C`, umask 022.
- `PYTHONHASHSEED` is either fixed for evaluation or made irrelevant by the
  rules above; the hash-seed sweep enforces the latter.
- The evaluator's Python version is part of the evaluation environment. Two
  evaluator versions may produce different derivations from the same source;
  this is recorded, not hidden.

---

## 16. Risks and non-goals

**Risks**

- Purity is enforced, not guaranteed by the language. The gates reduce the
  risk; they do not eliminate it.
- Bootstrapping from nothing is impossible. A binary seed is required for M6,
  exactly as Guix needs `bootstrap-binaries`.
- Sandboxing is Linux-only. macOS has no user namespaces; it would need
  `sandbox-exec` or a Linux VM.
- Package definitions are coupled to one CPython minor version.
- Python has no macros. The abstraction layer is records, build systems, and
  decorators; users cannot define new syntax.
- Python evaluation is slower than a compiled language for huge package sets. The
  closure is small at this stage; the design does not depend on speed.

**Non-goals**

- Byte-identical `.drv` files with Nix or Guix.
- Running a Nix daemon or speaking its wire protocol.
- Reproducing Guix's bootstrap chain byte for byte.
- A general-purpose functional language.

---

## 17. Tooling

- **Poetry** for packaging and dependency management.
- **blackest** for formatting. It installs a `black` executable (it is a Black
  fork), so hooks call `black`.
- **basedpyright** in standard mode; `dataclass_transform` makes `@record`
  visible to the checker.
- **pytest** + **hypothesis** for tests.
- **import-linter** for the layer contract.
- **pre-commit** runs black (check), basedpyright, import-linter, and pytest.
- Runtime dependencies: stdlib only. The CLI uses `argparse`, not click,
  because it must run before any package exists.

---

## 18. Status

**M6 partial.** Implemented and tested:

- Nix base32 encode/decode with canonical-bit checks
- `Hash` with hex, base32, and SRI renderings; XOR-fold compression
- store paths: `source`, `text`, `output:<name>`, flat fixed-output
- canonical s-expression writer
- `Text` with store-path context, `Map`, `Lazy`, frozen records
- byte-exact NAR writer/reader with round-trip and read-only restoration
- SQLite schema, `LocalStore`, reference scanning, closure, `verify`, GC
- `Derivation`, `Output`, `DerivationGraph`, hash modulo, canonical `.drv` I/O
- `BuildEngine`, `BwrapSandbox`, staged outputs, logs, `--check`
- `Package`, `Origin`, `BuildSystem`, immutable `Phases`, `Shell`/`Run`/`Copy`
- Guix-faithful GNU phases: strip, linker cache, licences, documentation
  compression, and static output splitting
- `PackagePlan`, purity gate, hash-seed sweep, twenty-eight Guix conversions
- profile manifests, generations, atomic switch, rollback, GC roots
- `sods install/remove/upgrade/list-generations/roll-back/delete-generations/gc/size/graph/describe`
- narinfo, Ed25519 signatures, local binary cache, `sods substitute`
- `sods build hello` and `sods build FILE.drv`, both with `--check`
- `sods verify PACKAGE` builds, rebuilds, and reports reproducibility
- Unix-socket daemon with peer credentials, group sockets, server-side builds,
  optional build users, threaded serving, and `DaemonStore`
- `--daemon`/`--daemon-socket` on build, store, manager, and system commands
- `OperatingSystem` value, service records, and `sods system build CONFIG.py`
- `sods import pypi`, `crates`, `git`, and `hackage` with local-index tests
- `sods shell` and `sods repl` with profile search paths
- recursive substitute references and `install --substitute-url`
- `sods cache keygen` and signed local cache publishing
- NAR export/import and `sods copy` for daemon-to-store transfer
- `sods builder --stdio`, `CommandStore`, and SSH remote build+copy
- Guix bootstrap seed manifest/verifier, the pure bootstrap packages
  (`bootstrap-binaries`, binutils, glibc, and GCC 4.8.2), GNU Make 4.4.1,
  GCC 4.9.4, GCC 5.5.0, GCC 7.5.0, GCC 10.5.0, GCC 12.5.0, Python 3.11,
  a Linux 6.6 kernel, binutils 2.42, and the optional authenticated TLS daemon
  listener

568 tests pass, 67 network tests pass when selected, 7 QEMU tests are skipped
offline,
basedpyright reports 0 errors, and all five import-linter contracts are kept.

Deferred: the Guile/builder-closure decision and a matching store root.
