# SODS — Roadmap

Architecture lives in `DESIGN.md`. This file is the development plan: what is
next, what is deliberately deferred, and what "done" means for each milestone.

## Conventions

- Each milestone has an **exit criterion** that is a test, not a feeling.
- A milestone is not expanded into a new phase until the previous exit passes.
- Anything postponed goes into "Open paths", with the reason.
- Package conversions carry conformance levels C0–C4 (see `DESIGN.md` §14).

---

## M0 — Core values and hashing

**Status: complete.**

- [x] Nix base32, canonical-bit validation, known vectors, hypothesis round-trip
- [x] `Hash` (hex/base32/SRI), XOR-fold compression
- [x] store paths: `text`, `source`, `output:<name>`, flat fixed output
- [x] canonical s-expression writer
- [x] `Text` with context; `Map`; `Lazy`; `record`
- [x] `sods hash` CLI
- [x] core purity audit (subprocess with an audit hook)
- [x] import-linter contract
- [x] external oracle: `cache.nixos.org` narinfo test

**Exit:** 58 tests pass; basedpyright clean; the Nix cache path is reproduced
exactly.

---

## M1 — The store

**Status: complete.**

- [x] NAR writer/reader, deterministic, round-trip tests
- [x] SQLite schema and migrations (`ValidPaths`, `Refs`,
      `DerivationOutputs`, `Realisations`, `SchemaVersion`, `Config`)
- [x] `add_text_to_store`, `add_path_to_store` (flat and recursive)
- [x] reference scanning over raw bytes and symlink targets
- [x] closure query; `verify`
- [x] GC: mark from roots, sweep, delete rows transactionally; empty roots are
      refused unless `collect_all`/`--all` is explicit
- [x] database bound to its store directory via `Config`
- [x] `NarDirectory` canonicalises entries and rejects duplicates
- [x] `sods store add / add-text / query / paths / verify / gc`
- [x] `LocalStore` behind the `Store` protocol
- [ ] `repair` (deferred to M5, when substitutes make it meaningful)

**Exit met:** a directory containing a stored path's hash part is scanned and
registered as a reference; closure is correct; GC keeps the closure of a root
and removes read-only trees; `verify` catches a tampered file; the NAR writer is
byte-identical to the NAR served by `cache.nixos.org`.

**Notes:** tests use a temp store directory and temp database. `/sods/store` is
only needed for end-to-end runs. `add_text_to_store` trusts explicit references;
`add_path_to_store` scans by default.

---

## M2 — Derivations and C0 fixtures

**Status: complete (C1 deferred to M4).**

- [x] `Derivation` and `Output` (input-addressed and fixed)
- [x] output path derivation for `out` and named outputs
- [x] derivation hashing, including the fixed-output blanking rule, canonical
      input ordering by hash, and output ordering by name
- [x] `allowed_references` validated against inputs and included in `.drv`
      references
- [x] canonical `.drv` write/read, round-trip, stable bytes
- [x] context coverage check: every `Text` reference appears in the inputs
- [x] `sods drv show / path / hash`
- [x] `tools/guix_snapshot.py`: pinned Codeberg fetch → `.scm` snapshots
- [x] C0 source fixtures for `bzip2`, `diffutils`, `ed`, `findutils`,
      `coreutils`, `file`, `gawk`, `grep`, `gzip`, `hello`, `lzip`,
      `make`, `ncurses`, `patch`, `readline`, `sed`, `tar`, `which`, `xz`,
      `zlib`, `zstd`, `sqlite`, `python-attrs`
- [x] C0 network tests against the real upstream sources
- [ ] `tools/convert.py` and the C1 checker (moved to M4)
- [ ] pinned copy of Guix's `gnu-build-system.scm` phase list (M4)

**Exit met:** the twenty-eight packages pass C0 without building anything; the same
derivation built by two code paths has one hash and one set of paths; the hash
is independent of the store directory; input derivation paths are replaced by
hashes.

---

## M3 — Build engine

**Status: complete.**

- [x] `BwrapSandbox`; `NullSandbox` refuses rather than faking a sandbox
- [x] build root assembly, `/proc` and `/dev`, clean environment
- [x] log capture, `SOURCE_DATE_EPOCH`, `TZ`, `LC_ALL`, umask
- [x] output registration, reference scan, `allowed_references`
- [x] `--check` rebuild and NAR-hash comparison
- [x] host-toolchain bridge: `impure_host_toolchain`, `substitutable=False`
- [x] `sods build FILE.drv`
- [x] full GNU hello build and run in the network test

**Exit met:** GNU hello builds and runs under bubblewrap; `--check` produces the
same NAR; an impure derivation marked substitutable is rejected.

**Notes:** the host bridge is temporary. It exposes the host root read-only and
must never be exportable or substitutable. The deterministic sandbox workdir
`/mnt` is required for reproducible debug info. File outputs and a minimal
input-only root are M6.

---

## M4 — Language layer and first conversions

**Status: complete (partial).**

- [x] `package`, `origin`, `package_scope`
- [x] build systems: `trivial`, `copy`, `gnu`, `pyproject`, `cmake`
- [x] phase algebra: `replace`, `before`, `after`, `delete`, `skip`
- [x] step values: `Shell`, `Run`, `Copy` (`Substitute`, `PatchShebang`,
      `Mkdir`, `Chdir` deferred)
- [x] `override`, `override_attrs`, `call_package`
- [ ] `fix` / `rec_scope` (deferred)
- [x] AST purity policy for `sods/pkgs/packages`
- [x] hash-seed sweep over the package set
- [x] `tools/convert.py`: Guix fixture → Python skeleton
- [x] phase-name/flag C1 contract against the pinned Guix `%standard-phases`
      list (ordered subset; full parity deferred)
- [x] `bash`, `bc`, `bison`, `bzip2`, `coreutils`, `diffutils`, `ed`,
      `file`, `findutils`, `flex`, `gawk`, `grep`, `gzip`, `hello`,
      `lzip`, `m4`, `make`, `ncurses`, `patch`, `readline`, `sed`, `tar`,
      `which`, `xz`, `zlib`, `zstd`, `sqlite` pass C0–C3s
- [ ] `python-attrs` C3s (needs a host Python with pip/build backends; C0/C1
      pass)
- [x] `sods verify <package>` (build, rebuild, and report C3s)
- [x] `sods build hello`

**Exit met for the host-toolchain packages:** the twenty-seven C-level
packages build,
run, and `--check`; the purity gate and hash-seed sweep pass.  Full package
manager UX moves to M5.

---

## M5 — Profiles, substitutes, and CLI

**Status: complete (partial).**

- [x] profile generations, atomic switch, rollback
- [x] manifests and transactions
- [x] `install`, `remove`, `upgrade`, `list-generations`, `roll-back`
- [x] `sods shell` and `sods repl`
- [x] GC roots from profiles and `result` links
- [x] `sods gc`, `sods size`, `sods graph`
- [x] narinfo parsing, ed25519 signatures, local binary cache
- [x] cache key generation and signed publishing (`sods cache keygen/add`)
- [x] `sods substitute`
- [x] `--substitute-urls` integration into `install`
- [x] `sods describe`
- [x] `sods repl`
- [x] recursive substitute dependency fetching
- [x] generation deletion policy (`delete-generations`)

**Exit met:** install → upgrade → rollback → gc works through the CLI with a
real GNU hello build, and a signed local cache round-trips through
`sods substitute`.

---

## M6 — Daemon, bootstrap, system

**Status: partial.**

- [x] `sods daemon`: unix socket, peer credentials, socket groups, threaded requests, server-side builds
- [x] client authentication; build users and group; multi-user permissions
- [x] `DaemonStore`
- [x] `--daemon`/`--daemon-socket` on build, store, package-manager, and system commands
- [x] pinned Guix bootstrap seed (five tarballs) with fetch/verify/seed/unpack
- [x] seed packages: static userland, Linux headers, binutils, glibc, GCC 4.8.2
- [x] pure package builds with a seeded `bash` builder, `PATH`, and `SODS_INPUTS`
- [x] bootstrap GCC compiles and runs a C hello under bubblewrap
- [x] removed the hex0…hex52 ladder (preserved at the `hex-ladder-final` tag)
- [x] GNU Make 4.4.1 built from source with the bootstrap GCC/binutils
- [x] gcc-4.9 built from source with the bootstrap toolchain
- [x] gcc-5 built from source with gcc-4.9
- [x] gcc-7 built from source with gcc-5
- [x] gcc-10 built from source with gcc-7
- [x] gcc-12 built from source with gcc-10
- [x] first converted package built purely: `hello` uses the seeded bash,
      gcc-12, make, binutils, headers, and store glibc with no host `/usr`
- [x] stage-2 toolchain: pure m4, bison, findutils, Linux 6.6 headers, and
      glibc 2.41 built reproducibly in the store
- [x] full GCC 12.5 stage-2 built from source; `cc-glibc` adds the target
      runtime paths; binutils 2.42 and glibc 2.41 rebuilt by that compiler
- [x] pure base runtime so far: coreutils 9.1, sed 4.9, grep 3.11, tar
      1.35, bash 5.2.37 (bundled readline), gawk 5.3.0, gzip 1.14, xz
      5.4.5, zstd 1.5.7, pkgconf 3.0.7, and openssl 3.5.9 against glibc
      2.41 (all reproducible); perl 5.38.2 is now reproducible after
      pinning its configuration metadata; Python 3.11.9-stage2 is pure
      and reproducible
- [x] Python 3.11 built from source with gcc-12
- [x] replace the one impure seed extraction with a fully seeded `tar`/`xz`
- [x] NAR export/import and `sods copy` daemon-to-store transport
- [x] remote builders over SSH stdio (`sods builder --stdio`, `CommandStore`)
- [x] optional native authenticated TCP/TLS listener
- [x] PyPI importer: `sods import pypi PROJECT [--version V] [--json]`
- [x] crates.io, git, and Hackage importers
- [x] `sods.system`: operating-system record and services
- [x] rootfs/initrd/ISO assembly with an `/init` service manager for
      `/etc/sods/services`, including restart policy and dependency ordering
- [x] Linux 6.6.30 kernel built with gcc-12 and source-built Kconfig tools
- [x] source-built binutils 2.42 for the kernel assembler/linker
- [x] source-built flex, bc, findutils, zlib, and libelf for the kernel
- [x] source-built bison for the kernel (with gnulib compatibility defines)
- [x] QEMU boot verification (source kernel prints `SODS_BOOT_OK`)
- [x] `system image --userland DIR` installs converted package binaries,
      copies their ELF library closure, and boots a C init whose `/bin/sh`
      is the converted bash with coreutils services
- [x] `tools/build_seed_userland.py` rebuilds bash, sed, grep, and tar with
      the seed gcc and source-built glibc, and the QEMU test boots them
      without host libc or `-cpu max`
- [x] C4 comparison harness (`sods c4 compare`)
- [x] host-independent pure profile test: bwrap exposes only the store and
      profile, and bash/coreutils/sed/Python/OpenSSL run without host `/usr`
- [x] seed-free base closure: glibc strips build debug info, and the pure
      packages remove generated build-path metadata, so the runtime closure
      of all 13 base packages is just the base packages plus glibc
- [x] toolchain self-hosting: stage-3 GCC (`gcc-12.5.0-stage3`) is built by
      the stage-2 compiler, its runtime closure is four seed-free nodes
      (stage-3 GCC, glibc, stage3-sysroot, sed), and stage-4 glibc
      (`glibc-2.41-stage4`) is built by stage-3 GCC with a single-node
      closure; both pass `--check`
- [x] decision: stage-4 glibc is the base-profile target.  `base4.py`
      rebuilds the 13 pure base packages with `cc-stage4` and
      `glibc-2.41-stage4`
- [x] stage-4 base closure: 14 nodes (13 packages plus glibc-2.41-stage4),
      0 seed nodes; binaries and a bwrap-only profile run; reproducible via
      `tools/build_stage4_base.py --verify-closure`
- [x] stage-4 base exposed in the package registry: individual
      `bash-stage4`/`coreutils-stage4`/... names plus the `stage4-base`
      group; `sods install stage4-base` expands to all 13 suffixed
      manifest entries, and describe/remove understand the group
- [x] signed binary cache can be served over HTTP with `sods cache serve`
- [x] signed-cache CI round-trip: the publish job uploads a signed cache
      and public key, and the consume job substitutes it over HTTP into a
      fresh store without the publisher store or secret key
- [x] signed cache published on a long-lived HTTPS host: branch
      `signed-cache` at
      `https://raw.githubusercontent.com/jwezel/sods/signed-cache/`;
      consumed into an empty store with signature, reference, content, and
      store.verify checks
- [x] one real stage-4 closure published and consumed over HTTPS:
      `coreutils-9.1-stage4` plus `glibc-2.41-stage4`, xz-compressed and
      signed at
      `https://raw.githubusercontent.com/jwezel/sods/signed-cache/stage4-49185876558/`;
      signature, references, `store.verify()`, and `ls --version` all pass
- [x] consume-only CI run 49206441156 re-fetches that real closure over
      HTTPS into an empty runner store and asserts signature, references,
      `store.verify()`, and `ls --version` (8s, no rebuild)
- [x] populated working store at `/sods/store` with the 13-package
      stage-4 base plus `glibc-2.41-stage4`; `/sods/state` holds the DB and
      `default` profile generation 1; paired ZFS snapshots `@0-empty`,
      `@1-toolchain`, `@2-base`, `@3-profile` on
      `pool1/DATA/sods/{store,state}`
- [x] local Caddy HTTPS cache at `https://cache.sods.test/` serving
      `/srv/sods-cache` with the full 14-node signed xz closure; verified
      signature, references, `store.verify()`, and `ls 9.1` from an empty
      store over HTTPS
- [x] host-matrix workflow covers Debian, Fedora, and Arch containers
- [x] Arch/CachyOS leg replicated locally in a fresh venv: 574 passed,
      7 skipped
- [x] Debian trixie leg replicated with Podman: 567 passed, 14 skipped
- [x] Fedora latest leg replicated with Podman: 565 passed, 16 skipped
- [x] host-matrix executed on GitHub Actions (run 49136285390):
      Arch 572 passed/16 skipped, Debian 572/16, Fedora 570/18; all
      three jobs succeeded
- [x] signed-cache round-trip executed on GitHub Actions (run 49136285504):
      publish and consume jobs both succeeded with an artifact-only cache
- [x] clean-room self-hosting build on GitHub Actions (run 49141670165,
      2h54m): stage-3 GCC closure 4 nodes/0 seed, stage-4 glibc 1/0, and
      stage-4 base 14/0, all built from an empty store
- [x] stage-4 profile install/run on GitHub Actions (run 49161119017):
      `sods install stage4-base` produced generation 1, and a bwrap profile
      ran bash/ls/sed/python3/openssl with only the store and profile
      mounted
- [x] actual C4 measurements for bash, bison, bzip2, coreutils, diffutils, ed,
      file, findutils, flex, gawk, grep, gzip, hello, lzip, m4, make,
      ncurses, patch, readline, sed, tar, which, xz, zlib, zstd, and sqlite
      (all non-equal)
- [x] bc 1.07.1 measured against pinned Guix bc 1.08.2 (version mismatch)
- [x] C4 phase/output fidelity: strip, docs, licences, linker cache, static outputs
- [x] Guix-compatible derivation hash and output-path computation (`sods drv guix`)
- [x] byte-exact ATerm emission and round-trip (`sods drv guix --emit`)
- [ ] reproduce Guix's hello builder, env, and input closure (blocked: Guile)
- [ ] match the Guix store root and bootstrap toolchain
- [ ] broader Guix conversion set
- [x] Linux-only sandbox documented; macOS deferred

**Partial exit:** a local client can use the daemon through the full `Store`
protocol, peers are authenticated, builds run in the daemon (optionally as
build users), and an `OperatingSystem` value materialises a configuration store
object.  The seed, GNU Make, gcc-4.9 through gcc-12, and Python 3.11 are
fully source-built; the image boots under QEMU, and C4 is measured but not
yet reached.

---

## Open paths

- **Content-addressed derivations** (floating CA). Deferred: the hash-modulo
  and realisation model must be right first. The `Output` sum already has room.
- **Derivation JSON.** Implemented as `sods drv show --json`; the canonical
  text remains the hash contract.
- **Remote builders.** SSH stdio is implemented (`sods builder --stdio`,
  `CommandStore`, `--builder-command`, `--from-command`); native
  authenticated TCP/TLS is implemented as an opt-in daemon listener.
- **Binary cache signing key management.** Implemented as `sods cache keygen`
  and `sods cache add`; key distribution to clients is manual.
- **`sods import guix`.** Full Scheme parsing is out of scope; the snapshot tool
  only extracts the fields needed for C0/C1.
- **Reproducible Python bytecode.** Not needed for derivations; note it if
  `pyproject-build-system` ever ships `.pyc` files.
- **Cross-compilation.** `system` is a field from M2; the build environment and
  `--target` handling are M6+.
- **Windows/macOS sandbox.** Requires a different sandbox backend, not just a
  flag.
- **Performance.** Package-set evaluation speed is not a bottleneck yet; profile
  before optimising.

---

## Remaining blockers

The repository is green and the local, multi-user, importer, profile, substitute,
and daemon milestones are implemented.

- **Bootstrap chain:** complete from the fully seeded userland through
  Python 3.11.  Seed origins fall back to Guix substitute NARs, so the
  chain survives an `alpha.gnu.org` outage.
- **Bootable image:** rootfs/initrd/ISO assembly, a source-built Linux kernel,
  binutils, and source-built Kconfig/libelf tools exist; the image boots under
  QEMU (via both `-kernel`/`-initrd` and the GRUB ISO), prints
  `SODS_BOOT_OK`, and `/init` starts enabled services from
  `/etc/sods/services` before reporting `SODS_SERVICES_OK`.  `system image
  --config DIR` merges a `sods system build` tree into the image, and
  `--os CONFIG.py` builds the config and merges it in one step.  `--init
  FILE` replaces the shell init with a supplied binary; the freestanding C
  init in `src/sods/init.c`, compiled by the source-built gcc-12, reads
  `/etc/sods/services`, runs commands through `/bin/sh -c`, and restarts
  services marked `restart=1` under QEMU.  `--userland DIR` (repeatable)
  overlays converted package outputs on the seeded rootfs: their `bin` and
  `sbin` files are copied, `ldd` is used to collect the shared-library
  closure, and the libraries land in `/usr/lib` and `/usr/lib64` with
  `/lib` as a symlink.  One QEMU test boots host-toolchain bash and
  coreutils; a second boots bash, sed, grep, and tar rebuilt by
  `tools/build_seed_userland.py` against the source-built bootstrap glibc,
  with the default QEMU CPU and no host libc.  In both cases the seeded
  `bin/sh` is a decoy that must never run; the seed-linked service prints
  `BASH_ALIVE`, two `beta` lines, and the tar member `hostname`.
  Services
  may request restart, and the parent reaps them continuously.  Dependencies
  are written in topological order at config-build time.
- **C4 measurements:** the harness has run against real Guix for `hello`,
  `zlib`, and `sqlite`; all three differ, with the gaps recorded below.

---

## C4 measurements

Measured with the pinned Guix commit (`guix time-machine`), the SODS package
built from source, and `guix hash -r` as the NAR oracle:

| Package | SODS NAR | Guix NAR | Equal |
|---|---|---|---|
| hello 2.12.3 | `1r84jzfwy198ji76dvicm3vpcnn78925r67mcx6pw5yq4fcr87n6` | `0grj57xbkhac4x4bx3pmjppf2aamk0dksk5ddgrmax0glf13yrnr` | no |
| zlib 1.3.1 | `0i8kwp078g5ln04agnjxjk7p7vc0xgljg57cxr7z8c56119l2sxz` | `0g1a33xydi9mfm7fb5r59sazzl6ih4jrd0j48axb1ba5shysrd33` | no |
| sqlite 3.39.3 | `0mdb217rbkxnz4zsq8h9mn8vmks9xry50zfgaibavf86i04bc3br` | `0rq7ndzb5xyqkji2jms286kj4dbxl5762iyja7b8hjwcajvr2cd6` | no |
| gzip 1.14 | `0jw8dzy2k495vwh4wdh7j7f0dnhdnlsgg4aw5hf1nag46xpplawl` | `10qmw5yy87and30kxjcyz930w6gl339c7r9qmdgrmhz01wvn9al0` | no |
| sed 4.9 | `0asi1gx6qlphi896hgxf1j0xl03kaymglp3g57fqal4gbbpv3imk` | `1pap3i53njbaq9zy6gyrkb4r2rgl0jq7jyqsi96mckh02w8c2bxb` | no |
| grep 3.11 | `1xnyhz547hljm60ghcp07nyhs9rk7dnbh06zzrypisk7gkaniw44` | `04pkmq456vk13rk9vsa3zahy6h3kqs9f3fw0gz0nx814rz59dm0b` | no |
| diffutils 3.12 | `1pbkmh8qz269vwvn44zw2n8ng1wiklhxrjn7ab19w4f0lxqgk9cx` | `0n51wb6ymglpxp92554vxigs2vy48pxqpyzfgvsjxp5ib35d6vww` | no |
| xz 5.4.5 | `1l2pzij5sl42vckkzjil022diwxhf516nxrh8wkf8whf8cxww8y8` | `04c15c8p32vdipidq80pqjq35mp2d25jz1d6niz1x19x2a4qk8wd` | no |
| which 2.21 | `11mvqvy80nb3b72vrq7jhsi8r99rivb7qa8wqaanqfadqacz9i85` | `1kp2m6cwp966vl4wg11j9wgd3mwhvhb7hb7pdiizkkq9agij843r` | no |
| findutils 4.10.0 | `04xrfkfiaxg96hvggliq5p6x6lp7d4w8gzrqc75y9z0lchhkr57l` | `16sddacl5jrsq2mxqmbfi4qcacij9a2zbzaqcqpv3xa4qhsmbhqf` | no |
| tar 1.35 | `0k67q5wg8ih3n3zpjqkr0abdqxrav1pkl0fkc6kw75ircgrdg0xf` | `18ibpjc494v4fn7z8fxc29wdi0aj8kqpsnwfi2d32k446zsy6jml` | no |
| lzip 1.25 | `051wqqj3vlwcciyhch1cgmvv0kax2iq12marn0aqb7hmzgn9ljjd` | `0r4995fh8lsiaifr4w47hb5svcybpp402wmnw0klz960m7yj14fh` | no |
| ed 1.21 | `02iwzn2wmripjl1fjl9zzf8bjxf550gn1n9kc31rvk6k6mjjviqc` | `1xwgcinjx6kwqy7zdw2cjbrj41rygqrjl0v40ld3kkyaqhjw86cl` | no |
| patch 2.8 | `1vma7w4xyv5mv8plcd7wg88l4182n10v7vjsn1mp9f2zlqp6p0gf` | `02hd5c0kd687h5kxrpz0pg0wh4li1sm8wg2phyd7wklz8w90zv6z` | no |
| bzip2 1.0.8 | `1l296dy2d0rzq7brnh8hnq1r073jl4xjkh0xy6i7yq2zrza69ss2` | `1jhcrbfq4f5iz3gj74q6xff43pl1pih7glxw62bfmm25qwdr4vb1` | no |
| make 4.4.1 | `1jnsghp9dbjlpk3awmw00x8q4m8f0vjmjj31ckyrhp3j1zrpi20m` | `1nvh41ph7p3z19f0kbaiqivnsd8dhw5jdqnnsnbhmm25sv08dxcm` | no |
| file 5.46 | `00cimn1kqlqkgiglf4zvsgz7wkf3kkn2bs9kcxgpshhgf0rwaa25` | `0qjqq3x540yc2m17d3nmik7yx71mxc503mwl3gaymcxiryf936ms` | no |
| coreutils 9.1 | `0vfprx6hfbw1j15zjmgn60g6xbp1rnqzynf02w0ziafci3xpszsv` | `1pfp9jb9pras1ii85nyywxnymang8jxnk34jnr5yvysyg7rw93da` | no |
| gawk 5.3.0 | `0dq2mw30z0vh2r40h554y2lk4qqmppbwh7gn8qy09q070zs2czla` | `0k2pjaigb5p8ybwh0lkkzvmwllsww3y0j03429r8mzmyz273wxpd` | no |
| bash 5.2.37 | `1aryd97sild5rr7lhjlglfhymxy7jd4klb8r4rfinvr3d5fdnfq9` | `045jlvj74z5rq69mg2gxgwm2hfpxyl5kwk4v07hwzskwasm1i30l` | no |
| bison 3.8.2 | `1y8s8c3dbcs621w32h9rx9pb4bm019byyx3m0zllgxy022da3nz9` | `1hp6ai6m4wb4y6q5c524cygdcv9m6cjijcqx26wb2h8g3jwpxa33` | no |
| flex 2.6.4 | `147y3dg1ycgvs8k4xjh14dc4683zvhnz5896mfblv4mmihvhjfjv` | `15qsgcgi1afvfi6k1sb4p0g1xk69q4qj3659ajp0wfwj7n5rkyg1` | no |
| m4 1.4.19 | `0wcm7grxhx197nsba5azindymkjyvpx4b2fszmldzgzgqs5007sn` | `0lzl9dzjzac3ay962hky08wchjqqnl0znrf9f5x7r811xjs3xqzj` | no |
| readline 8.2.13 | `1cxpzjpsy49r501f0q8gid2xl5yvpbv7gd9gj3qgi0gr9cqjla4x` | `1pirr7hn9ccqfw636dmp6ibnp6f0issli2pbzgj6awixyi86rpby` | no |
| ncurses 6.2.20210619 | `05ayvd1hn571aryxr242kg2pcmx1w3kr100k7hwahajd1a6bx2i0` | `1f6pn5gnrf0yfcbqd8y7a94fc4y36cjk5rk0pfiy7yzch8l6wikh` | no |
| zstd 1.5.7 | `0dspk6ihrwckyynzrsxyjnii9qiirm929byi9sldy6b9s9g239a1` | `0h51na6arnzxzmcx6nkh4m1l3f1s366qx7ak47qp4phzzslw4szw` | no |

`bc` 1.07.1 tracks the kernel tool; the pinned Guix package is `bc` 1.08.2.
Its comparison is therefore version-mismatched: SODS
`18xsprh4fgxpjv3fclcsp4dm6l82yfpgm5a25y9rmdqw84bj3mxm` vs Guix
`0kl6pa86isvyvyzxxh3mcbdsj9kd6lcj1b83sixd7glzjqz0x1vf` (not equal).

Named outputs are measured with `--output static` (and `doc` for ncurses):

| Package | SODS NAR | Guix NAR | Equal |
|---|---|---|---|
| zlib 1.3.1 static | `1gka4jvqjd92qxg2fxccf223f7vkiw8lkgnimx0gi6d12h5j5y3n` | `0iz6h5njmh5q45ahlc1fzw508y08miyf80b5in76w6mapq2g9imk` | no |
| sqlite 3.39.3 static | `1rmyycfqda5mqh9cgikcfsw2s3rw0fv6v43w9n6va4kqncas23cg` | `0vz0fyj8vir92ynwpd65qg6brrlrnq6blwz68mnhb2szzviz2w2d` | no |
| xz 5.4.5 static | `0ji7c9h3fiibp63ll6zpi0mvrcv52v7bwa9a4qszryc0l8kw3vzq` | `0z8zvqfh3qcs92brw705j513wsikm1hrcyza9vsy09fma95kmpv7` | no |
| bzip2 1.0.8 static | `1l1xxalvzhs9yybfdp0z525fl12wc0jp11gfr2vgzhhmazsw3550` | `09gnn9qy1h9zimjp4qlvnnbwdyfzvjbwwqf8n86dw4icdj0cpzzj` | no |
| ncurses 6.2.20210619 doc | `0v3ibamygq8i6b0vfwfs8bii4vp46kh83mnw5v6jam3q4rhq27md` | `1qkgb6d9a8byljvlf416y8vfgainpbn1w96nm2h4jp8adamw0c33` | no |
| zstd 1.5.7 lib | `16hv7c835a4npxwl4jl8857j4x590g2x5wig8c2jr5wpklc12c5c` | `0yv6fcl7yrsc0nc0cx7zb6a3zrspa9p17i7al4l3ncdnk4yaa94g` | no |
| zstd 1.5.7 static | `1xc1d8gs9lxq77scbaicirkksvspldncz21d3r8ff5yfdp7rfaf3` | `0j51i1kzf1ikwyd2a0fda295k9s4ynzzy2a6cv1hz8ck1liv6rvi` | no |

The phase/output gaps are now closed.  A converted package strips ELF files
and archives, writes a dynamic linker cache, installs licence files into
`share/doc`, compresses Info pages with gzip and man pages with zstd, removes
`share/info/dir`, and splits a declared `static` output.  `diffutils`, `grep`,
`bash`, `bc`, `bison`, `bzip2`, `coreutils`, `ed`, `file`, `findutils`,
`flex`, `gawk`, `gzip`, `hello`, `lzip`, `m4`, `make`, `patch`, `readline`,
`sed`, `tar`, `which`, `xz`, `zlib`, and `sqlite` trees now match Guix
exactly except for their binaries, generated scripts, and the store prefix
embedded in `.pc` and `.la` files.  Man pages now follow Guix's compressor
rule: gzip unless the package declares the converted `zstd` as an input.
`tar` is the one package that does so, and its man page is compressed by the
store `zstd` 1.5.7; this is a wiring demonstration, not a Guix recipe change
(Guix's tar does not take zstd as an input).

That residue is structural: SODS hosts the conversions under
`/tmp/sods-c4-store` and links against the host toolchain, so executables keep
the host interpreter and build id, and path-recording files carry another
prefix.  C4 requires identical derivations and store paths from a full
bootstrap, so it stays out of reach until that layout matches.  A Guix-gated
network test (`tests/network/test_c4_guix.py`) keeps the comparison live.

## Store layout: verified

The store-path math was already Guix-compatible (`makeStorePath` prints
`:sha256:` and XOR-folds the digest into 20 bytes), so the blocker was the
derivation hash.  `sods drv guix FILE` now reads a real Nix/Guix
`Derive(...)` ATerm, recursively hashes its input derivations, and reproduces
the declared output paths:

```
$ sods drv guix /gnu/store/...-hello-2.12.3.drv
Name: hello-2.12.3
  out: /gnu/store/z41alj60i5a0jvbl56s0nj4h6gnrwn5v-hello-2.12.3 (OK)
$ sods drv guix /gnu/store/...-zlib-1.3.1.drv
Name: zlib-1.3.1
  out: /gnu/store/l9b9afkpdp6l5nv3yn5gf26jvm00ky49-zlib-1.3.1 (OK)
  static: /gnu/store/7zid9jk09rj08hk3vqpv4cy64lbx47zr-zlib-1.3.1-static (OK)
```

The algorithm matches Guix in both directions: a derivation's own hash masks
its output paths and output-valued environment entries, input derivations hash
with their real output paths, fixed-output derivations hash
`fixed:out:[r:]<algo>:<hash>:<path>`, and argument order is preserved while
environment keys, sources, inputs, and outputs are sorted.  Single-output,
multi-output, and fixed-output derivations all verify.

Emission is byte-exact: `sods drv guix --emit` re-serialises a parsed
derivation to the same ATerm bytes Guix wrote, and the round-trip is tested on
the real `hello` derivation.  `--json` exposes the fields for inspection.

The remaining gap is content, not syntax.  Guix's `hello` derivation is:

```
builder  /gnu/store/...-guile-3.0.9/bin/guile
args     6 (guile module paths plus the generated builder)
env      2 keys (LC_CTYPE, out)
inputs   23 derivations
sources  2
```

SODS's `hello` derivation is now a pure seed build:

```
builder  /sods/store/...-bootstrap-binaries-20131110/bin/bash
args     2 (-c and the SODS phase script)
env      SODS_* keys; PATH contains only store directories
inputs   7 (seed bash/binutils/glibc/headers/sysroot, gnu-make, gcc-12)
sources  1
```
The binary requests the store `bootstrap-sysroot` loader and `ldd` resolves
only store paths.  Strict C4 equality is no longer the target; the release
gate is SODS-native reproducibility plus host independence.

Reproducing Guix's builder therefore requires **Guile**, which the seed
deliberately excludes, plus the full glibc/gcc/bash/coreutils closure and
Guix's compiled module-import files.  Strict C4 for Guix's GNU-build-system
packages is unreachable under the current no-Guile constraint.  This needs an
explicit decision: allow Guile from source, or redefine the C4 target for
SODS-native builders.

## Immediate next actions

1. Move the bootstrap `signed-cache` branch to object storage/CDN for real
   closures; GitHub raw caps individual files at 100 MB.
