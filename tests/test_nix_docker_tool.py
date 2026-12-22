'''Tests for the tools/nix-docker wrapper.'''

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
WRAPPER = ROOT / 'tools' / 'nix-docker'


def _fake_docker(tmp_path: Path) -> tuple[Path, Path]:
  bin_dir = tmp_path / 'bin'
  bin_dir.mkdir()
  args_file = tmp_path / 'docker-args.txt'
  docker = bin_dir / 'docker'
  docker.write_text(
    '#!/bin/sh\nprintf "%s\\n" "$@" > "$DOCKER_ARGS_FILE"\nprintf "ok\\n"\n',
    encoding='utf-8',
  )
  docker.chmod(0o755)
  return bin_dir, args_file


def test_nix_docker_wraps_docker_with_pinned_image_and_mounts(
  tmp_path: Path,
) -> None:
  bin_dir, args_file = _fake_docker(tmp_path)
  env = os.environ.copy()
  env.update(
    {
      'PATH': f'{bin_dir}:{env["PATH"]}',
      'DOCKER_ARGS_FILE': str(args_file),
      'SODS_REPO_ROOT': '/tmp/repo-test',
      'SODS_NIX_IMAGE': 'nixos/nix:test@sha256:deadbeef',
      'SODS_NIX_VOLUME': 'test-nix-volume',
    }
  )
  completed = subprocess.run(
    [str(WRAPPER), 'eval', '--json', '--expr', '1 + 1'],
    capture_output=True,
    text=True,
    env=env,
    check=False,
  )
  assert completed.returncode == 0, completed.stderr
  assert completed.stdout == 'ok\n'
  args = args_file.read_text(encoding='utf-8').splitlines()
  assert args[0:2] == ['run', '--rm']
  assert '--entrypoint' in args
  assert '/nix/var/nix/profiles/default/bin/nix' in args
  assert 'test-nix-volume:/nix' in args
  assert '/tmp/repo-test:/tmp/repo-test:ro' in args
  assert 'nixos/nix:test@sha256:deadbeef' in args
  assert args[-4:] == ['eval', '--json', '--expr', '1 + 1']


def test_nix_docker_reports_missing_docker(tmp_path: Path) -> None:
  env = os.environ.copy()
  env['PATH'] = str(tmp_path)
  completed = subprocess.run(
    [str(WRAPPER), '--version'],
    capture_output=True,
    text=True,
    env=env,
    check=False,
  )
  assert completed.returncode == 127
  assert 'docker is not installed' in completed.stderr
