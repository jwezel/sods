# Contributing to SODS

Contributions are welcome. For substantial changes, open an issue first so the
design and scope can be agreed before work begins. Participation in project
spaces is covered by [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## Ground rules

- SODS is licensed under GPL-3.0-or-later. By contributing you agree that your
  changes are provided under the same license.
- Evaluation is pure and execution is a separate program. Keep package
  definitions declarative and keep effects in the planner, store, or build
  engine.
- Respect the layering contracts in `pyproject.toml` (`import-linter`); do not
  weaken them to make a change pass.
- Never commit secrets, cache signing keys, credentials, or local scratch files.
- Security problems must not be filed as public issues; follow
  [`SECURITY.md`](SECURITY.md).

## Development setup

Follow the Installation section of [`README.md`](README.md):

```sh
git clone https://github.com/jwezel/sods.git
cd sods
poetry install
poetry run pre-commit install
```

## Making a change

1. Open an issue or comment on an existing one for non-trivial work.
2. Write the failing test first where the change is testable, then implement
   the smallest change that makes it pass.
3. Keep commits focused; use concise imperative subjects (for example
   `Fix closure calculation for self-references`).
4. Update [`CHANGELOG.md`](CHANGELOG.md) under `[Unreleased]` for user-visible
   changes, and update documentation alongside behavior changes.
5. Run the checks before committing:

```sh
poetry run pre-commit run --all-files
poetry run pytest -m "not network and not slow"
```

Network tests (`poetry run pytest -m network`) use external mirrors,
repositories, and `https://cache.sods.dev/`; run the relevant subset when the
change touches source fetching, builds, substitutes, or the public cache.

## Pull requests

Pull requests should describe the problem, the chosen approach, and the
verification performed. The pull request template lists the required checks.
Changes are merged once CI and review are green; releases follow
[`RELEASING.md`](RELEASING.md).
