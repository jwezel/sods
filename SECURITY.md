# Security policy

## Supported versions

Security fixes are applied to the latest released version (currently the
`0.2.x` series).

## Reporting a vulnerability

Do not open a public issue for a security problem. Report it privately through
GitHub's private vulnerability reporting:

**https://github.com/jwezel/sods/security/advisories/new**

Please include the affected component, the SODS version and environment, a
minimal reproduction or proof of concept, and the impact you believe it has.

## Scope

Areas of particular interest include:

- sandbox isolation in `src/sods/engine/sandbox.py` (bubblewrap invocation,
  mounts, host bridges);
- store-path and NAR integrity in `src/sods/core/`, `src/sods/store/`, and
  `src/sods/drv/` (hash confusion, path traversal, symlink handling, races);
- substitute verification and cache handling in `src/sods/subst/`;
- daemon and remote-builder authorization in `src/sods/daemon/` and
  `src/sods/cli/builder.py`;
- integrity of the public substitute repository at `https://cache.sods.dev/`
  and the `sods-cache-1` signing key;
- the starfish public-store builder (`tools/catch_up_public_store.py`), its
  generated cache contents/source archives, and the public-store signing-key
  boundary (the secret key must stay outside the web root with restricted
  permissions and an offline backup).

Vulnerabilities in upstream packages or their build systems are generally out
of scope unless SODS's integration makes them exploitable in a new way.

When testing, use only your own stores and read-only requests to public
infrastructure; do not disrupt `cache.sods.dev` or attempt to exhaust its
resources.

## Disclosure

We aim to acknowledge reports within seven days and to agree on a coordinated
disclosure date, normally within 90 days of the report. Reporters are credited
in the release notes unless they prefer otherwise.
