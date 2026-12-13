'''Host-independent profile smoke test.

The pure base is already built in the prepared store named by
``SODS_PURE_STORE``/``SODS_PURE_DB``.  This test assembles a profile and runs
it inside bwrap with the store and profile only; there is no host ``/usr`` or
host library path.
'''

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from sods.core.values import Map
from sods.lang.plan import PackagePlan
from sods.pkgs.base import (
  bash_pure,
  coreutils_pure,
  gawk_pure,
  grep_pure,
  gzip_pure,
  openssl_pure,
  pkgconf_pure,
  python_pure,
  sed_pure,
  tar_pure,
  xz_pure,
  zstd_pure,
)
from sods.profile.manifest import Manifest, ManifestEntry
from sods.profile.profile import ProfileManager, create_generation
from sods.store.store import LocalStore

pytestmark = pytest.mark.network


@pytest.mark.skipif(
  not os.environ.get('SODS_PURE_STORE') or not os.environ.get('SODS_PURE_DB'),
  reason='set SODS_PURE_STORE and SODS_PURE_DB to a prepared pure store',
)
def test_a_pure_profile_runs_without_host_usr(tmp_path: Path) -> None:
  if shutil.which('bwrap') is None:
    pytest.skip('bubblewrap is required')
  store = LocalStore(os.environ['SODS_PURE_STORE'], Path(os.environ['SODS_PURE_DB']))
  try:
    plan = PackagePlan(store)
    packages = (
      bash_pure,
      coreutils_pure,
      sed_pure,
      grep_pure,
      tar_pure,
      gawk_pure,
      gzip_pure,
      xz_pure,
      zstd_pure,
      pkgconf_pure,
      openssl_pure,
      python_pure,
    )
    manifest = Manifest()
    for package in packages:
      output = plan.graph.output_paths(plan.derivation(package))['out']
      manifest = manifest.add(
        ManifestEntry(package.name, package.version, Map.of(out=output.path))
      )
    manager = ProfileManager(
      'host-independent',
      state_dir=tmp_path / 'state',
      store_dir=store.store_dir,
    )
    generation = create_generation(manager, store, manifest)
    profile = Path(generation[2].path)
    command = [
      'bwrap',
      '--unshare-all',
      '--die-with-parent',
      '--tmpfs',
      '/tmp',
      '--ro-bind',
      store.store_dir,
      store.store_dir,
      '--ro-bind',
      str(profile),
      str(profile),
      '--proc',
      '/proc',
      '--dev',
      '/dev',
      '--clearenv',
      '--setenv',
      'PATH',
      f'{profile}/bin',
      '--setenv',
      'LC_ALL',
      'C',
      '--chdir',
      '/tmp',
      f'{profile}/bin/bash',
      '-c',
      'set -e; echo $((6*7)); '
      'ls --version | head -1; '
      'sed --version | head -1; '
      'python3 -c "print(6*7)"; '
      'openssl version',
    ]
    completed = subprocess.run(
      command,
      capture_output=True,
      text=True,
      check=False,
      timeout=60,
    )
    assert completed.returncode == 0, completed.stderr
    assert '42\n' in completed.stdout
    assert 'GNU coreutils' in completed.stdout
    assert 'GNU sed' in completed.stdout
    assert 'OpenSSL 3.5.9' in completed.stdout
  finally:
    store.close()


SEED_MARKERS = (
  'bootstrap-',
  'gcc-12.5.0',
  'modern-sysroot',
  'cc-glibc',
  'cc-stage2',
  'stage2-sysroot',
  'binutils-2.42',
  'gcc-5.5.0',
  'gcc-4.8.2',
  'gcc-4.9.4',
  'gcc-7.5.0',
  'gcc-10.5.0',
)


@pytest.mark.skipif(
  not os.environ.get('SODS_PURE_STORE') or not os.environ.get('SODS_PURE_DB'),
  reason='set SODS_PURE_STORE and SODS_PURE_DB to a prepared pure store',
)
def test_pure_base_closure_has_no_seed_paths() -> None:
  from sods.pkgs.base import perl_pure

  store = LocalStore(os.environ['SODS_PURE_STORE'], Path(os.environ['SODS_PURE_DB']))
  try:
    plan = PackagePlan(store)
    closure = set()
    for package in (
      bash_pure,
      coreutils_pure,
      gawk_pure,
      grep_pure,
      gzip_pure,
      openssl_pure,
      perl_pure,
      pkgconf_pure,
      python_pure,
      sed_pure,
      tar_pure,
      xz_pure,
      zstd_pure,
    ):
      output = plan.graph.output_paths(plan.derivation(package))['out']
      closure |= set(store.closure([output]))
  finally:
    store.close()

  seeds = sorted(
    str(path) for path in closure if any(marker in str(path) for marker in SEED_MARKERS)
  )
  assert seeds == []
