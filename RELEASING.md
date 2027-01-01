# Releasing SODS

## Versioning

SODS follows [Semantic Versioning](https://semver.org/). Releases are tagged
`vMAJOR.MINOR.PATCH`.

While the major version is zero, minor releases may include breaking changes
and patch releases are reserved for backwards-compatible fixes. After 1.0,
breaking changes require a major version bump.

The version is stored in two places and must stay equal:

- `pyproject.toml` (`[project].version`)
- `src/sods/__init__.py` (`__version__`)

## Changelog

`CHANGELOG.md` follows Keep a Changelog. Before tagging, move the entries for
the release from `[Unreleased]` into a new `## [X.Y.Z] - YYYY-MM-DD` section
and add links for the new tag.

## Release checklist

1. Ensure `main` is green in CI (`host-matrix`, `quality`, cache round-trip)
   and the working tree is clean.
2. Verify the release locally:

   ```sh
   poetry run python tools/check_release.py vX.Y.Z
   poetry run pre-commit run --all-files
   poetry run pytest -m "not network and not slow"
   poetry run pytest -m network tests/network/test_public_cache.py
   ```

3. For changes affecting hashing, the sandbox, profiles, or substitutes,
   confirm reproducibility on a populated store, for example:

   ```sh
   poetry run python tools/build_stage4_base.py \
     --store-dir /sods/store \
     --db /sods/state/db/db.sqlite \
     --log-dir "${TMPDIR:-/tmp}/sods-release-logs" \
     --verify-closure --check
   ```

4. If the packaged closure changed, rebuild, sign, and publish the public
   cache, then confirm `https://cache.sods.dev/` serves the new reference
   paths (see the maintainers' private operations notes outside this
   repository).
5. Commit the release prep, tag it, push the branch and tag:

   ```sh
   git tag -a vX.Y.Z -m "SODS X.Y.Z"
   git push origin main
   git push origin vX.Y.Z
   ```

6. Create the GitHub release from `CHANGELOG.md`:

   ```sh
   gh release create vX.Y.Z --title "SODS X.Y.Z" --notes-file - <<'NOTES'
   ...release notes from CHANGELOG.md...
   NOTES
   ```

   If the release does not exist when the tag workflow finishes, the workflow
   creates it with generated notes; edit the notes afterwards to match
   `CHANGELOG.md` if desired. The tag-triggered `release` workflow verifies
   that the tag, package version, changelog entry, formatting, types, import
   contracts, offline tests, and public cache test all agree, then builds the
   wheel and sdist and attaches them to the release.

7. Publish the verified release artifacts to PyPI with maintainer credentials
   from `~/.pypirc` (or `POETRY_PYPI_TOKEN_PYPI`):

   ```sh
   poetry build
   poetry publish --dist-dir dist
   ```

   Verify `https://pypi.org/project/sods/` reports the new version and both
   wheel and sdist before announcing it. Do not upload locally modified or
   untagged artifacts.

## Cache key rotation

The public cache is signed by `sods-cache-1`. Do not rotate or delete an old
key without publishing the new key alongside it and documenting a transition
period, because clients pin the key name and public key string they trust.
The starfish public-store host is the trusted signing host; its key is at
`/home/j/.config/sods/cache.key` (mode `0600`, outside `/srv/sods-cache`).
Back up the secret key offline outside the repository and never place it in
`/srv/sods-cache` or another web root.
