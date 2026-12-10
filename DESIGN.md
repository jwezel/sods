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

This is the SSH transport.  A native authenticated TCP/TLS listener remains
optional future work.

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
- **Conversions**: `hello`, `zlib`, and `sqlite` pass C0, C1, and C3s with the
  host-toolchain bridge.  `python-attrs` passes C0/C1; its C3s build needs a
  host Python with pip/build backends and is deferred.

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

`sods bootstrap list` describes the built-in artifacts.  `seed` writes
`seed.json`, each source, and each assembled binary; `verify` re-assembles every
source and checks both the source-derived and on-disk hashes.  `stage0` and
`stage1` assemble the built-in sources, verify their hashes, write executables,
and `--run` executes them.

The seed currently carries one hundred thirteen artifacts:

- **stage0** (`hex0-exit42`): a 132-byte x86-64 ELF that performs `exit(42)`.
  Its source is plain hex0 (hex pairs, whitespace, `#` comments).
- **stage1** (`hex1-stage1`): a 160-byte x86-64 ELF that writes `stage1\n` and
  exits 0.  It is written in hex1, adding `:label` definitions and `!label`
  signed 32-bit relative references, and uses a RIP-relative `lea`.
- **hex1 assembler** (`hex1-assembler`): a 9,256-byte freestanding static x86-64
  ELF that reads hex1 on stdin and writes bytes on stdout.  It is built from
  `tools/hex1_assembler.c` with `-nostdlib -static` (no libc), embedded as hex0
  so the seed reproduces it without a compiler.
- **hex2 assembler** (`hex2-assembler`): another 9,256-byte freestanding static
  ELF, written in hex1 (from `tools/hex2_assembler.c`) and assembled by the
  hex1 assembler.  It adds `@label` 64-bit absolute addresses (base 0x400000).
- **stage2** (`hex2-stage2`): a 161-byte ELF that writes `hex2\n` using a
  `movabs` with an absolute `@message` reference.
- **hex3 assembler** (`hex3-assembler`): a 9,304-byte freestanding static ELF,
  written in hex2 (from `tools/hex3_assembler.c`).  It adds `+label` 32-bit
  absolute and `~label` 8-bit relative references.
- **stage3** (`hex3-stage3`): a 159-byte ELF that writes `hex3\n` using a short
  jump and a 32-bit absolute `+message` reference.
- **hex4 assembler** (`hex4-assembler`): a 9,424-byte freestanding static ELF,
  written in hex3 (from `tools/hex4_assembler.c`).  It adds `.byte`, `.word`,
  `.long`, and `.quad` numeric data directives.
- **stage4** (`hex4-stage4`): a 156-byte ELF that writes `hex4\n` using
  `.byte` directives for the message.
- **hex5 assembler** (`hex5-assembler`): a 9,512-byte freestanding static ELF,
  written in hex4 (from `tools/hex5_assembler.c`).  It adds `.ascii` strings
  (with escapes) and `.zero` padding.
- **stage5** (`hex5-stage5`): a 156-byte ELF that writes `hex5\n` using an
  `.ascii "hex5\n"` directive.
- **hex6 assembler** (`hex6-assembler`): a 9,592-byte freestanding static ELF,
  written in hex5 (from `tools/hex6_assembler.c`).  It adds `.org` image
  placement and labels as expressions in data directives.
- **stage6** (`hex6-stage6`): a 180-byte ELF that writes `hex6\n`, places the
  message at `0x4000a0` with `.org`, and emits a `.long message` pointer.
- **hex7 assembler** (`hex7-assembler`): a 9,624-byte freestanding static ELF,
  written in hex6 (from `tools/hex7_assembler.c`).  It adds `label+N` and
  `label-N` arithmetic in data directives.
- **stage7** (`hex7-stage7`): a 181-byte ELF that writes `hex7\n`, places the
  message at `0x4000a0`, and emits both `message-0x400000` and
  `message+4`.
- **hex8 assembler** (`hex8-assembler`): a 9,952-byte freestanding static ELF,
  written in hex7 (from `tools/hex8_assembler.c`).  It adds `.equ` symbols and
  expression evaluation over them.
- **stage8** (`hex8-stage8`): a 181-byte ELF that writes `hex8\n` and uses
  `.equ message_offset`/`.equ message_pointer` for its data words.
- **hex9 assembler** (`hex9-assembler`): a 14,248-byte freestanding static ELF,
  written in hex8 (from `tools/hex9_assembler.c`).  It adds `.include "PATH"`
  composition with an 8-deep include stack and a 64 KiB per-file limit.
- **stage9** (`hex9-stage9`): a 181-byte ELF that writes `hex9\n`; include
  composition is covered by a separate test that splits the stage across files.
- **hex10 assembler** (`hex10-assembler`): a 14,248-byte freestanding static
  ELF, written in hex9 (from `tools/hex10_assembler.c`).  It adds a lazy
  symbol table: forward `.equ` references, `.` as the definition-site image
  address, and circular-reference detection.
- **stage10** (`hex10-stage10`): a 192-byte ELF that writes `hex10\n`, stores
  `.` at its definition point, and resolves a forward `.equ` alias.
- **hex11 assembler** (`hex11-assembler`): a 14,648-byte freestanding static
  ELF, written in hex10 (from `tools/hex11_assembler.c`).  It adds `.object`,
  `.global`, and `.extern`, and emits ``SODSOBJ1`` relocatable objects with
  text, symbols, and abs32/abs64/rel32/rel8 relocations.
- **hex11 linker** (`hex11-linker`): a 9,504-byte freestanding static ELF,
  written in hex10 (from `tools/hex11_linker.c`).  It concatenates object text
  at ``0x400000``, checks global/external symbols, and applies relocations.
- **stage11** (`hex11-stage11`): a 192-byte ELF that writes `hex11\n`; the
  multi-object linker is exercised by a separate runnable test.
- **hex12 compiler** (`hex12-compiler`): a 9,544-byte freestanding static ELF,
  written in hex11 (from `tools/hex12_compiler.c`).  It compiles a small
  imperative language (``let``, assignment, ``putchar``, ``exit``, integer
  expressions with ``+ - *`` and variables) to a complete hex11 image.
- **stage12** (`hex12-stage12`): the compiler's 341-byte image for a program
  that prints `hex12\n`; the seed stores the emitted hex11 source and the
  verifier reassembles it.
- **hex13 compiler** (`hex13-compiler`): a 10,096-byte freestanding static ELF,
  written in hex11 (from `tools/hex13_compiler.c`).  It adds comparisons
  (``== != < <= > >=``), ``if``/``else``, ``while``, and ``{ }`` blocks with
  label backpatching.
- **stage13** (`hex13-stage13`): the compiler's 615-byte control-flow image
  that prints `hex13\n`; the seed stores the emitted hex11 source.
- **hex14 compiler** (`hex14-compiler`): a 14,728-byte freestanding static ELF,
  written in hex11 (from `tools/hex14_compiler.c`).  It adds ``fn`` definitions,
  parameters, locals, ``return``, stack frames, and ``call``/``ret`` with
  deferred call fixups for forward and recursive calls.
- **stage14** (`hex14-stage14`): the compiler's 619-byte image for a
  function/loop program that prints `hex14\n`.
- **hex15 compiler** (`hex15-compiler`): a 14,992-byte freestanding static ELF,
  written in hex11 (from `tools/hex15_compiler.c`).  It adds string and byte
  array literals in a data section, ``p[i]`` byte loads, ``p[i] = v`` stores,
  and ``puts`` over NUL-terminated strings; the data segment is writable.
- **stage15** (`hex15-stage15`): the compiler's 265-byte image that passes a
  string to a function and prints it with ``puts`` (`hex15\n`).
- **hex16 compiler** (`hex16-compiler`): a 15,400-byte freestanding static ELF,
  written in hex11 (from `tools/hex16_compiler.c`).  It adds static pointer
  types (``ptr8``/``ptr64``), ``word[...]`` arrays, scaled pointer arithmetic,
  typed loads/stores, and ``bytes()``/``words()`` casts.
- **stage16** (`hex16-stage16`): the compiler's 378-byte image for a word
  array traversed through a scaled pointer, printing `hex16\n`.
- **hex17 compiler** (`hex17-compiler`): a 20,008-byte freestanding static ELF,
  written in hex11 (from `tools/hex17_compiler.c`).  It adds typed function
  signatures (``p: ptr8``, struct parameters, ``-> ptr8``/``-> Struct``
  returns) with checked calls/returns, plus struct declarations, struct
  literals, and ``p.field`` loads/stores.
- **stage17** (`hex17-stage17`): the compiler's 626-byte image combining
  typed ``ptr8`` parameters, a pointer-returning function, and struct fields
  to print `hex17\n`.
- **hex18 compiler** (`hex18-compiler`): a 20,224-byte freestanding static ELF,
  written in hex11 (from `tools/hex18_compiler.c`).  It adds inline nested
  struct fields with 8-byte-aligned offsets/sizes, recursive struct literals,
  struct arrays, and ``arr[i].field`` access through scaled struct pointers.
- **stage18** (`hex18-stage18`): the compiler's 634-byte image using a struct
  array, a nested struct, and a typed field function to print `hex18\n`.
- **hex19 compiler** (`hex19-compiler`): a 20,424-byte freestanding static ELF,
  written in hex11 (from `tools/hex19_compiler.c`).  It adds ``alloc(n)``
  (8-byte-aligned bump allocation over a 1 MiB zeroed heap beyond the image)
  and ``free(p)`` (a no-op).  Out-of-heap allocations exit 1.
- **stage19** (`hex19-stage19`): the compiler's 568-byte image copying a word
  array into an allocated byte buffer, printing `hex19\n`, then freeing it.
- **hex20 compiler** (`hex20-compiler`): a 20,512-byte freestanding static ELF,
  written in hex11 (from `tools/hex20_compiler.c`).  It adds lexical block
  scopes with shadowing/duplicate detection and a first-fit free list: freed
  blocks are reused by later allocations, with 16-byte headers.
- **stage20** (`hex20-stage20`): the compiler's 884-byte image that frees a
  buffer, reuses it, prints `hex20\n` inside a scoped block, then frees again.
- **hex21 compiler** (`hex21-compiler`): a 24,640-byte freestanding static ELF,
  written in hex11 (from `tools/hex21_compiler.c`).  It adds allocator block
  splitting (with a remainder block) and address-ordered insertion with
  previous/next coalescing, plus ``==``/``!=`` on pointers.
- **stage21** (`hex21-stage21`): the compiler's 2,119-byte image that splits a
  freed block, coalesces it back, checks pointer inequality, and prints
  `hex21\n`.
- **hex22 compiler** (`hex22-compiler`): a 24,928-byte freestanding static ELF,
  written in hex11 (from `tools/hex22_compiler.c`).  It adds a ``fnptr`` type,
  function names as values (absolute address fixups, including forward
  references), indirect calls through locals, ``fnptr`` parameters/returns,
  and function pointers in structs.
- **stage22** (`hex22-stage22`): the compiler's 926-byte image dispatching
  through a function-pointer parameter to print `hex22\n`.
- **hex23 compiler** (`hex23-compiler`): a 25,912-byte freestanding static ELF,
  written in hex11 (from `tools/hex23_compiler.c`).  It prepends a built-in
  standard library written in the language itself: ``strlen``, ``strcmp``,
  ``strcpy``, ``div10``/``mod10``, and ``print_int`` (decimal, including
  negatives).  Duplicate function names are rejected.
- **stage23** (`hex23-stage23`): the compiler's 2,585-byte image using
  ``strcpy``/``strcmp``/``strlen``/``print_int`` to print `hex23\n`.
- **hex24 compiler** (`hex24-compiler`): a 27,800-byte freestanding static ELF,
  written in hex11 (from `tools/hex24_compiler.c`).  It adds a ``write``
  builtin and printf-style formatting (``printf0``–``printf3``, ``%d``/``%s``/
  ``%c``/``%%``) that formats into a heap buffer and writes it with one
  syscall.  Integer parameters accept raw pointers for ``%s`` formatting.
- **stage24** (`hex24-stage24`): the compiler's 5,049-byte image using
  ``printf3("%s%d%c", ...)`` to print `hex24\n`.
- **hex25 compiler** (`hex25-compiler`): a 28,320-byte freestanding static ELF,
  written in hex11 (from `tools/hex25_compiler.c`).  It adds ``include "path"``
  composition (8-deep, 64 KiB per file) and top-level ``const NAME = EXPR;``
  integer constants usable in functions and constant expressions.
- **stage25** (`hex25-stage25`): the compiler's 5,204-byte image reading
  global constants to print `hex25\n`.
- **hex26 compiler** (`hex26-compiler`): a 28,472-byte freestanding static ELF,
  written in hex11 (from `tools/hex26_compiler.c`).  It adds top-level
  ``global NAME = EXPR;`` mutable cells stored in the data section, readable
  and assignable from functions, including pointer values via raw integers.
- **stage26** (`hex26-stage26`): the compiler's 5,206-byte image using a
  global position counter to print `hex26\n`.
- **hex27 compiler** (`hex27-compiler`): a 28,536-byte freestanding static ELF,
  written in hex11 (from `tools/hex27_compiler.c`).  It adds a ``read(ptr,
  len)`` builtin so programs can consume stdin.
- **hex27 tokenizer** (`hex27-tokenizer`): the first self-hosted compiler
  component, written in the hex27 language (`tools/hex27_tokenizer.sods`) and
  compiled by hex27.  It reads stdin, tokenizes numbers/words/strings/
  operators, and emits one ``num``/``id``/``str``/``op`` token per line.
- **hex28 compiler** (`hex28-compiler`): a 28,560-byte freestanding static ELF,
  written in hex11 (from `tools/hex28_compiler.c`).  It adds forward function
  prototypes (`fn f(...) -> T;`) and raises the function limit to 128, enough
  to compile larger self-hosted components.
- **hex28 parser** (`hex28-parser`): the second self-hosted compiler component,
  written in the language (`tools/hex28_parser.sods`).  It parses functions,
  blocks, let/set, putchar/puts/return, if/else, while, calls, and precedence
  expressions, emitting a canonical S-expression AST.
- **hex29 compiler** (`hex29-compiler`): a 32,704-byte freestanding static ELF,
  written in hex11 (from `tools/hex29_compiler.c`).  It adds integer ``/`` and
  ``%`` operators, including in constant expressions.
- **hex29 code generator** (`hex29-codegen`): a self-hosted generator written
  in the language (`tools/hex29_codegen.sods`) for a small subset (let/set,
  putchar, exit, and ``+ - * / %`` expressions with four register variables).
  It emits a complete ELF image as hex11-compatible text.
- **hex30 compiler** (`hex30-compiler`): a 32,704-byte freestanding static ELF,
  written in hex11, with higher limits for self-hosted components (128
  functions/globals, 4096 data/call fixups).
- **hex30 code generator** (`hex30-codegen`): the self-hosted generator
  extended with functions, parameters, stack frames, locals, returns, and
  calls (including nested and recursive calls).  It emits complete ELF images
  as hex11 text and matches the C compiler on function fixtures.
- **hex31 code generator** (`hex31-codegen`): the self-hosted generator with
  comparisons (`== != < <= > >=`), `if`/`else`, `while`, and nested blocks.
  Branch and loop fixtures match the C compiler's behavior.
- **hex32 code generator** (`hex32-codegen`): the self-hosted generator adds
  string literals (with escapes) emitted into a data section, `p[i]` byte
  loads, `p[i] = v` stores, and `puts`.  String/index fixtures match the C
  compiler.
- **hex33 code generator** (`hex33-codegen`): the self-hosted generator adds
  a 1 MiB zeroed bump heap (`alloc`) extending `p_memsz` beyond the image,
  bounds-checked allocation, `free` (a no-op), and byte-pointer arithmetic.
- **hex34 compiler** (`hex34-compiler`): a 32,704-byte static ELF, written in
  hex11, with an increased global limit for the struct-capable generator.
- **hex34 code generator** (`hex34-codegen`): the self-hosted generator adds
  struct declarations, numeric struct literals in the data section, `.field`
  loads/stores, and struct pointers through locals, parameters, and returns.
- **hex35 code generator** (`hex35-codegen`): the self-hosted generator adds
  `const` declarations, `global` variables with constant initializers,
  statement-level calls, and a dynamically sized data-fixup table so global
  accesses are not capped at eight.
- **hex36 code generator** (`hex36-codegen`): the self-hosted generator
  pre-scans function signatures, accepts forward declarations, patches calls
  to later-defined functions, and stores up to 128 locals per function in a
  heap table instead of a fixed eight slots.
- **hex37 code generator** (`hex37-codegen`): the self-hosted generator adds
  `bytes`, `strlen`, and `read` builtins and a 64 KiB input buffer.  It
  compiles its own source, and the binary it produces reproduces itself
  byte-for-byte: the front end reaches a self-hosting fixed point.
- **hex38 code generator** (`hex38-codegen`): the self-hosted generator adds
  the `write(data, length)` builtin.
- **hex38 image assembler** (`hex38-assembler`): a self-hosted program that
  decodes the generator's hex text into a binary ELF image.  Piping the
  hex38 generator into this assembler builds a working code generator with no
  host assembler; that pipeline also reproduces itself byte-for-byte.
- **hex39 code generator** (`hex39-codegen`): the self-hosted generator
  prepends the standard library (strlen, strcmp, strcpy, print_int, format,
  printf0–printf3) to every source, so those routines are compiled by the
  generator itself rather than provided as builtins.
- **hex39 driver** (`hex39-driver`): the same front end with its output stage
  changed to write the final ELF image directly.  It compiles source to a
  runnable binary in one process and reproduces itself byte-for-byte.
- **hex40 compiler** (`hex40-compiler`): the host-built C compiler extended
  with short-circuit `&&`/`||`, unary `!` and `-`, so the larger self-hosted
  generator can be compiled.
- **hex40 code generator** (`hex40-codegen`): the self-hosted generator adds
  short-circuit logical operators, unary logical/arithmetic operators,
  function addresses as values, indirect calls through locals, and
  function-pointer parameters.
- **hex40 driver** (`hex40-driver`): the hex40 generator with the
  source-to-binary output stage; it reproduces itself byte-for-byte.
- **hex41 compiler** (`hex41-compiler`): the host-built C compiler adds the
  `slurp(path, buffer, size)` file-reading builtin used by the self-hosted
  preprocessor.
- **hex41 code generator** (`hex41-codegen`): the self-hosted generator
  expands `include "path"` lines recursively (up to four levels), keeps the
  prelude composition, and stores struct/field metadata in heap tables for
  sixteen structs and eight fields each.
- **hex41 driver** (`hex41-driver`): the hex41 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex42 compiler** (`hex42-compiler`): the host-built C compiler adds
  `for`, `switch`/`case`/`default`, and `break`.
- **hex42 code generator** (`hex42-codegen`): the self-hosted generator adds
  typed struct fields with computed offsets and sizes, nested struct literals
  and field chains, local/return type tracking, and `for`/`switch`/`break`.
- **hex42 driver** (`hex42-driver`): the hex42 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex43 compiler** (`hex43-compiler`): the host-built C compiler adds
  `continue`, `do`/`while`, `enum`, and `union`.
- **hex43 code generator** (`hex43-codegen`): the self-hosted generator adds
  continue targets for while/for/do, do/while parsing, enum constants, and
  union layout (all fields at offset zero).
- **hex43 driver** (`hex43-driver`): the hex43 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex44 compiler** (`hex44-compiler`): the host-built C compiler adds
  bitwise `& | ^ ~ << >>` and `typedef`.
- **hex44 code generator** (`hex44-codegen`): the self-hosted generator adds
  the bitwise operators with C-like precedence and typedef aliases in its
  type resolver and struct-literal path.
- **hex44 driver** (`hex44-driver`): the hex44 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex45 compiler** (`hex45-compiler`): the host-built C compiler adds
  `goto`, labels, and `sizeof(type)`.
- **hex45 code generator** (`hex45-codegen`): the self-hosted generator adds
  label definition/lookup, forward and backward goto fixups, and
  `sizeof` for scalars, structs, unions, and typedefs.  The code buffer grows
  to 128 KiB so the larger front end still self-compiles.
- **hex45 driver** (`hex45-driver`): the hex45 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex46 compiler** (`hex46-compiler`): the host-built C compiler adds
  `ptr(Struct)` types, `->` field access, `&` struct values, and struct
  array literals returning pointer-to-struct.
- **hex46 code generator** (`hex46-codegen`): the self-hosted generator adds
  the same pointer-to-struct types, `->`, `&`, and scaled struct-array
  indexing, with field-offset layout shared with the C compiler.
- **hex46 driver** (`hex46-driver`): the hex46 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex47 compiler** (`hex47-compiler`): the host-built C compiler adds
  sized integers (`char` 1, `short` 2, `int` 4, `long` 8), sized field
  loads/stores, natural struct-field alignment, and C-style casts.
- **hex47 code generator** (`hex47-codegen`): the self-hosted generator adds
  the same sized types, field access widths, struct layout, `sizeof` values,
  and cast truncation.
- **hex47 driver** (`hex47-driver`): the hex47 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex48 compiler** (`hex48-compiler`): the host-built C compiler adds
  typed globals (`global x: type = value;`), sized global loads/stores, and
  `static`/`extern` qualifiers with tentative `extern` definitions.
- **hex48 code generator** (`hex48-codegen`): the self-hosted generator adds
  the same typed globals and linkage qualifiers.  The input buffer grows to
  96 KiB so the larger front end still self-compiles.
- **hex48 driver** (`hex48-driver`): the hex48 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex49 compiler** (`hex49-compiler`): the host-built C compiler adds
  fixed-size global and local arrays with element-scaled indexing and sized
  stores, plus `const global` typed constants.
- **hex49 code generator** (`hex49-codegen`): the self-hosted generator adds
  the same array declarations, array load/store widths, and `const global`
  constants.
- **hex49 driver** (`hex49-driver`): the hex49 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex50 compiler** (`hex50-compiler`): the host-built C compiler adds
  array initializer lists, two-dimensional arrays with row-major indexing,
  and 2D element assignment.
- **hex50 code generator** (`hex50-codegen`): the self-hosted generator adds
  the same 1D/2D initializers, row/column metadata, and scaled 2D loads and
  stores.
- **hex50 driver** (`hex50-driver`): the hex50 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex51 compiler** (`hex51-compiler`): the host-built C compiler adds
  scalar pointer types (`ptr(int)`, `ptr(char)`, ...), `&`, `*p` reads and
  writes, scalar-pointer indexing, and array-to-pointer decay.
- **hex51 code generator** (`hex51-codegen`): the self-hosted generator adds
  the same scalar pointers, dereference, address-of, and pointer indexing.
- **hex51 driver** (`hex51-driver`): the hex51 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.
- **hex52 compiler** (`hex52-compiler`): the host-built C compiler adds
  variadic function definitions (`fn f(a: int, ...)`) with a hidden
  variadic count, `va_arg(i)`, and `va_count()`.
- **hex52 code generator** (`hex52-codegen`): the self-hosted generator adds
  the same variadic ABI, parameter prescan, `va_arg`, and `va_count`.
- **hex52 driver** (`hex52-driver`): the hex52 generator with the
  source-to-binary output stage, reproducing itself byte-for-byte.

`assembler` writes the hex1 assembler binary; `hex1 --source` runs it.
`hex2-assembler`/`hex2` build and run hex2 from hex1; `hex3-assembler`/`hex3`
build and run hex3 from hex2; `hex4-assembler`/`hex4` build and run hex4 from
hex3; `hex5-assembler`/`hex5` build and run hex5 from hex4; `hex6-assembler`/
`hex6` build and run hex6 from hex5; `hex7-assembler`/`hex7` build and run hex7
from hex6; `hex8-assembler`/`hex8` build and run hex8 from hex7;
`hex9-assembler`/`hex9` build and run hex9 from hex8; `hex10-assembler`/
`hex10` build and run hex10 from hex9; `hex11-assembler`/`hex11` build and run
hex11 from hex10; `linker` builds the object linker and `link --object` links
objects; `hex12-compiler` through `hex34-compiler` build the successive front
ends, `hex12`–`hex34` emit images, and `compile` uses the latest compiler;
`stage2 --run` through `stage26 --run` build and run the stages, `tokenizer`
builds the self-hosted hex27 tokenizer, `parser` builds the self-hosted hex28
AST parser, and `codegen` builds the self-hosted hex52 code generator.  Tests
check binary-vs-Python agreement at each stage, compose a stage from an
included file, exercise forward symbols and dot, link multiple objects,
compile straight-line, control-flow, function/recursion, string/array,
typed-pointer, struct/signature, nested-struct/array, allocator, scope,
free-list, split/coalesce, pointer-equality, function-pointer,
standard-library, formatted-output, constant, include-composition,
global-state, self-hosted-tokenizer, self-hosted-parser, and
self-hosted-forward/global/struct/heap-codegen programs, a self-hosting front-end fixed point, a self-hosted generator/assembler pipeline fixed point, and a self-hosted source-to-binary driver fixed point, including logical/unary operators, function pointers, includes, larger struct tables, typed/nested structs, for/switch control flow, continue/do-while, enums, unions, bitwise operators, typedefs, goto/labels, sizeof, struct pointers, struct arrays, sized integers, casts, typed globals, static/extern, fixed arrays, const globals, array initializers, 2D arrays, scalar pointers, and variadic functions, and run stage outputs.  This is the
self-hosting chain: hex0 → hex1 → hex2 → hex3 → hex4 → hex5 → hex6 → hex7 →
hex8 → hex9 → hex10 → hex11, with the binaries assembling the next stage.  The
hex12–hex34 compilers are higher-level front ends; they are still host-built
and their output goes through the hex11 toolchain, while hex27–hex52 begin the
self-hosted front end with a tokenizer, an AST parser, and a code generator
with functions, control flow, strings, data, a heap, and structs.  The
remaining chain (hex53 → … → gcc/Python, dropping the host bridge) is future
work.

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
The GC root is replaced atomically, so rebuilding keeps the new configuration
and lets the previous one be collected.

This is a configuration tree, not a bootable image.  A bootloader, kernel,
initrd, `/run/current-system`, and a Shepherd-style service manager are future
work.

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

Starter set: `hello` (GNU build system), `zlib` (C library, no deps), `sqlite`
(configure quirks), `python-attrs` (pyproject, pure Python).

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
- Python evaluation is slower than compiled Guile for huge package sets. The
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
- `PackagePlan`, purity gate, hash-seed sweep, four Guix conversions
- profile manifests, generations, atomic switch, rollback, GC roots
- `sods install/remove/upgrade/list-generations/roll-back/delete-generations/gc/size/graph/describe`
- narinfo, Ed25519 signatures, local binary cache, `sods substitute`
- `sods build hello` and `sods build FILE.drv`, both with `--check`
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
- bootstrap seed manifest/verifier, hex0–hex11 stages, linker, hex12–hex34 compilers, a self-hosted tokenizer, AST parser, and struct/heap code generator

545 tests pass, 14 network tests pass when selected, basedpyright reports 0
errors, and all five import-linter contracts are kept.

Deferred: the remaining M4 package-fidelity gaps, the hex53 → gcc/Python
bootstrap chain, broader Guix C4 measurements, and a bootable system image.
