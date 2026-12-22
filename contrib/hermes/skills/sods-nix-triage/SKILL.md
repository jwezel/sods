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
1. Read the queue entry and its `metadata`.
2. If the failure is systemic (mirror URLs, recursive source hashes, multiple
   outputs, missing build system, importer heuristic), fix it in the main SODS
   repository (`src/sods/importers/nix.py`, `imports/nix/eval-package.nix`,
   `src/sods/pkgs/buildsystems.py`, tests) and re-run the importer for the
   target attr.
3. Otherwise apply a minimal package fix in the generated package repository
   (`src/sods_packages/imported/nix_*.py`, manifest, generated registry).
4. Add/adjust tests for main-repository changes and run the offline pytest
   suite.
5. Build the package with the exact `sods build` command in the prompt. Iterate
   until the build succeeds.
6. Do not commit or push. Write the outcome JSON exactly as requested in the
   prompt.

You may install missing build dependencies with
`sudo apt-get update -qq && sudo apt-get install -y <packages>` (passwordless
sudo is configured for user `j`). Prefer minimal packages required to build the
target, avoid unrelated system changes, and mention installed packages in the
outcome summary. For Python packages use
`PIP_CONFIG_FILE=/dev/null /home/j/sods-import/triage/venv/bin/pip install ...`
because the system pip proxy config is unreachable. Only write a `needs-human`
outcome if the package cannot be built with available or installable
dependencies.
