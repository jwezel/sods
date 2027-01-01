---
name: sods-nix-triage
description: Triage one queued Nix package so it builds with SODS.
---

# SODS Nix package triage

You are invoked once per queued package by `tools/nix_triage.py`. Read
`/home/j/sods-import/triage/prompt.md` for the current target, queue entry, and
paths. Work only in `/home/j/sods-import/triage/sods` and
`/home/j/sods-import/triage/sods-packages`.

Procedure:
1. Read the queue entry header (attr, error) and its root `metadata`. Large
   `metadata.dependencyGraph` maps can be multi-megabyte: inspect individual
   nodes with a targeted python/jq command instead of dumping the whole file
   into the conversation. If the error reports `dependency graph has N
   packages (limit 128)`, do not raise the importer limit; either build a
   compact manual package from the root source/release or write a
   `needs-human` outcome naming the graph size.
   If the error is `missing source metadata`, first check whether the
   importer retry converts it. If not, inspect the Nixpkgs recipe with
   `nix eval` / `meta.position` for a wrapper source (`unwrapped`,
   `unresholved`, `originalSrc`, `paths`, or sibling attributes such as
   `*-unwrapped`, `-full`, `-with-plugins`). For a genuinely source-less
   recipe (FHS/binary wrapper, Ruby `bundlerApp`, source only inside
   `runScript`), write a compact manual package using the real upstream
   URL/hash or write a `needs-human` outcome naming the missing source. Never
   invent a URL or hash, and never install host packages to satisfy the build.
   Nixpkgs-tree fetch scripts (`nix-prefetch-git`, `nix-prefetch-hg`, other
   `nix-prefetch-*` wrappers) have no upstream release: follow the existing
   `src/sods_packages/imported/nix_nix_prefetch_scripts.py` package, which
   fetches the script from the pinned Nixpkgs revision and wraps it with
   `bash`/`coreutils` (plus `findutils`/`gawk`/`gnused`/`gnugrep`/`jq` when the
   script calls them). Do not add VCS tools (`git`, `mercurial`, `subversion`)
   to `inputs`: their SODS build chains (perl/python) exceed the session budget,
   and Nixpkgs' wrapper leaves them on PATH as the existing nix-prefetch-scripts
   package does. Drop a VCS input that a restored manual package carries.
   An error of the form `<attr>: importer retry converts it to <package>, but
   build validation failed` means the importer already converts the attr with
   the current code and the package is in the packages repository's manifest:
   fix its build instead of chasing the outdated failure that queued it.
   If a queue entry is `source-unavailable`, it is not a triage target: its
   Nixpkgs source is a local path, a `requireFile`/custom download with no URL,
   an `applyPatches` wrapper whose patches SODS cannot represent, or a VCS
   scheme SODS does not fetch (`lp:` Bazaar, CVS). Do not invent a URL
   or hash; leave it for manual packaging.
   A Nix stdenv (`stdenv-linux`, `gccStdenv`, `clangStdenv`, ...) or a
   `makeSetupHook` setup hook (`installShellFiles`, `*-hook`, ...) is a build
   environment, not a package. If a queue entry is one of them, the importer
   classifies it `not-a-package`; do not write a manual package or a
   `needs-human` outcome for it — write the `not-a-package` outcome.
2. If the failure is systemic (mirror URLs, recursive source hashes, multiple
   outputs, missing build system, importer heuristic), fix it in the main SODS
   repository (`src/sods/importers/nix.py`, `imports/nix/eval-package.nix`,
   `src/sods/pkgs/buildsystems.py`, tests) and re-run the importer for the
   target attr.
3. Otherwise apply a minimal package fix in the generated package repository
   (`src/sods_packages/imported/nix_*.py`, manifest, generated registry).
   Flag text (`configure_flags`, `make_flags`) and phase scripts may reference
   paths with placeholders instead of shell plumbing: `@OUT@` is the package
   output and `@INPUT:<name>@` is a dependency output's store path, where
   `<name>` is the name `$SODS_INPUTS` lists (`@INPUT:expat@`,
   `@INPUT:openssl-dev@`, or the store name `@INPUT:expat-2.7.1@`). The planner
   substitutes them and records the dependency; an unknown name fails planning
   with `unknown input in @INPUT placeholder`.
4. Add/adjust tests for main-repository changes and run the offline pytest
   suite.
5. Build the package with the exact `sods build` command in the prompt. Iterate
   until the build succeeds. Dependency-chain builds and the full offline test
   suite regularly exceed the default command timeout and get killed
   mid-compile: pass the maximum command timeout (the triage unit raises
   Hermes' foreground timeout cap to 1800 seconds). A command killed at its
   timeout keeps the dependencies it already built in the store, so re-run the
   same command to continue instead of starting over. Write the outcome JSON
   (see the prompt) before starting any long-running build and refresh it after
   each milestone: a session killed at its time budget cannot write it
   afterwards, and the last recorded outcome carries your progress notes to the
   next session.
6. Do not commit or push. Write the outcome JSON exactly as requested in the
   prompt. Reserve `needs-human` for a definitive conclusion (source-less
   recipe, unsupported build system, graph above the importer limit, missing
   dependency); when the attr matches a terminal importer classification
   (`not-a-package`, `source-unavailable`, `unsupported-platform`,
   `already-provided`, `already-queued`, `unknown-attribute`), write that
   status as the outcome so the entry retires; when a slow dependency chain
   exhausts the session budget while the package still looks buildable, write
   `incomplete` and name the fixes you applied plus the remaining work. The
   harness preserves your uncommitted changes in both repositories and restores
   them at the start of the retry session (the prompt then opens with a note
   saying so: review the restored diff with `git status`/`git diff` before
   continuing).

Do not install system packages with `apt`, `pip`, or other host package
managers to satisfy build or runtime dependencies. Dependencies must be SODS
packages: add them to `inputs` / `native_inputs` from `sods.PACKAGES` or by
importing/creating the dependency package in the packages repository, and
verify those dependencies build with SODS. `impure_host_toolchain=True` only
bridges bootstrap host tools already present; do not add new host packages.
The importer converts explicit Nix dependency graphs into SODS `inputs`; if a
queued `dependencyGraph` fails, fix the failing dependency conversion before
the root package instead of bypassing it with apt. Queue errors of the form
`<attr>: dependency <pname>: <error>` name the blocking dependency after the
root attribute; a plain `<attr>: <error>` is a root failure. Only write a
`needs-human` outcome if a required dependency cannot be provided as a SODS
package.
