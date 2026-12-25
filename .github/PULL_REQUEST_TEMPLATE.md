## Summary

Describe what problem this change solves and how.

## Tests

- [ ] `poetry run pre-commit run --all-files`
- [ ] `poetry run pytest -m "not network and not slow"`
- [ ] Relevant network tests (`poetry run pytest -m network ...`) if source
      fetching, builds, substitutes, or the public cache are affected

## Checklist

- [ ] `CHANGELOG.md` updated under `[Unreleased]` for user-visible changes
- [ ] Documentation updated for behavior or usage changes
- [ ] Package definitions stay pure and `import-linter` layering contracts are
      preserved
- [ ] No secrets, cache signing keys, or local scratch files committed
