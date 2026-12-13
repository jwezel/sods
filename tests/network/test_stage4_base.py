'''Prepared-store checks for the stage-4-glbic base set.'''

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from sods.core.values import Map
from sods.lang.plan import PackagePlan
from sods.profile.manifest import Manifest, ManifestEntry
from sods.profile.profile import ProfileManager, create_generation
from sods.pkgs.base4 import (
  bash_stage4,
  coreutils_stage4,
  gawk_stage4,
  grep_stage4,
  gzip_stage4,
  openssl_stage4,
  perl_stage4,
  pkgconf_stage4,
  python_stage4,
  sed_stage4,
  tar_stage4,
  xz_stage4,
  zstd_stage4,
)
from sods.store.store import LocalStore

pytestmark = pytest.mark.network

PACKAGES = (
  bash_stage4,
  coreutils_stage4,
  gawk_stage4,
  grep_stage4,
  gzip_stage4,
  openssl_stage4,
  perl_stage4,
  pkgconf_stage4,
  python_stage4,
  sed_stage4,
  tar_stage4,
  xz_stage4,
  zstd_stage4,
)

SEED_MARKERS = (
  'bootstrap-',
  'gcc-5.5.0',
  'gcc-4.8.2',
  'gcc-4.9.4',
  'gcc-7.5.0',
  'gcc-10.5.0',
  'modern-sysroot',
  'cc-glibc',
  'cc-stage2',
  'stage2-sysroot',
  'binutils-2.42',
)


@pytest.mark.skipif(
  not os.environ.get('SODS_PURE_STORE') or not os.environ.get('SODS_PURE_DB'),
  reason='set SODS_PURE_STORE and SODS_PURE_DB to a prepared pure store',
)
def test_stage4_base_closure_and_binaries() -> None:
  store = LocalStore(os.environ['SODS_PURE_STORE'], Path(os.environ['SODS_PURE_DB']))
  try:
    plan = PackagePlan(store)
    outputs = {
      package.store_name: plan.graph.output_paths(plan.derivation(package))['out']
      for package in PACKAGES
    }
    if not store.is_valid_path(outputs[coreutils_stage4.store_name]):
      pytest.skip('stage-4 base set is not built in this store')
    closure: set = set()
    for path in outputs.values():
      closure |= set(store.closure([path]))
    seeds = sorted(
      str(path)
      for path in closure
      if path not in outputs.values()
      and any(marker in str(path) for marker in SEED_MARKERS)
    )
    assert seeds == []
  finally:
    store.close()

  checks = (
    (outputs[coreutils_stage4.store_name], ['ls', '--version'], 'GNU coreutils'),
    (outputs[sed_stage4.store_name], ['sed', '--version'], 'GNU sed'),
    (outputs[openssl_stage4.store_name], ['openssl', 'version'], 'OpenSSL 3.5.9'),
  )
  for output, arguments, expected in checks:
    completed = subprocess.run(
      [str(Path(output.path) / 'bin' / arguments[0]), *arguments[1:]],
      capture_output=True,
      text=True,
      check=False,
      env={**os.environ, 'LC_ALL': 'C'},
    )
    assert completed.returncode == 0, completed.stderr
    assert expected in completed.stdout
  completed = subprocess.run(
    [
      str(Path(outputs[python_stage4.store_name].path) / 'bin' / 'python3'),
      '-c',
      'print(42)',
    ],
    capture_output=True,
    text=True,
    check=False,
    env={**os.environ, 'LC_ALL': 'C'},
  )
  assert completed.returncode == 0, completed.stderr
  assert completed.stdout.strip() == '42'


@pytest.mark.skipif(
  not os.environ.get('SODS_PURE_STORE') or not os.environ.get('SODS_PURE_DB'),
  reason='set SODS_PURE_STORE and SODS_PURE_DB to a prepared pure store',
)
def test_stage4_profile_runs_without_host_usr(tmp_path: Path) -> None:
  if shutil.which('bwrap') is None:
    pytest.skip('bubblewrap is required')
  store = LocalStore(os.environ['SODS_PURE_STORE'], Path(os.environ['SODS_PURE_DB']))
  try:
    plan = PackagePlan(store)
    manifest = Manifest()
    outputs: dict[str, Path] = {}
    for package in PACKAGES:
      output = plan.graph.output_paths(plan.derivation(package))['out']
      if not store.is_valid_path(output):
        pytest.skip('stage-4 base set is not built in this store')
      outputs[package.name] = Path(output.path)
      manifest = manifest.add(
        ManifestEntry(package.name, package.version, Map.of(out=output.path))
      )
    manager = ProfileManager(
      'stage4',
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
