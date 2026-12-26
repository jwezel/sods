#!/usr/bin/env python3
'''Convert all Nixpkgs packages, resuming until every candidate has an outcome.'''

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
  sys.path.insert(0, str(TOOLS_DIR))

import nix_blacklist  # noqa: E402
import nix_import  # noqa: E402

from sods.core.errors import SodsError
from sods.importers.nix import list_nixpkgs_packages
from sods.pkgs import PACKAGES

GENERATED_MANIFEST = 'imports/nix/imported.json'
GENERATED_REGISTRY = 'src/sods_packages/__init__.py'

# Concurrent git readers (status refreshes, editors, index scans) hold the
# index lock for milliseconds.  The publisher must wait for such locks instead
# of crashing the worker and replaying a whole batch's imports.
LOCK_RETRIES = 8
LOCK_RETRY_SECONDS = 0.5
STALE_LOCK_SECONDS = 120.0

# The worker pulls the code repository (``--repo-root``) before every batch,
# but Python keeps already-imported modules in memory for the process
# lifetime.  Conversion fixes published by triage only apply after the process
# is replaced, so the batch loop restarts the importer when these paths move
# upstream.  The generated output repository (``--output-repo``) never holds
# these paths, so their changes must be read from the code repository.
CODE_PATHS = (
  'src/sods',
  'tools',
  'imports/nix/eval-package.nix',
  'imports/nix/blacklist.json',
  'imports/nix/nixpkgs.rev',
  'pyproject.toml',
)


class CodeChanged(Exception):
  '''Raised when the importer code on disk changed while batches were running.'''


def _merge_manifest(
  base: dict[str, Any], ours: dict[str, Any], theirs: dict[str, Any]
) -> dict[str, Any]:
  '''Three-way merge of the generated package manifest by package name.'''
  merged = dict(theirs)
  for name, entry in ours.items():
    if base.get(name) != entry:
      merged[name] = entry
  for name in base:
    if name not in ours:
      merged.pop(name, None)
  return merged


def _is_lock_error(text: str) -> bool:
  lowered = text.lower()
  return 'index.lock' in lowered or 'another git process seems to be running' in lowered


# ``git pull --rebase`` refuses to start when .git/FETCH_HEAD holds more than
# one merge candidate.  Fetch appends to that file, so a pull racing another
# fetch in the same checkout (an operator command, a status refresh) can leave
# a second entry behind and abort the whole worker.  A fresh fetch rewrites
# FETCH_HEAD with a single entry, so the pull can simply be retried once.
MULTIPLE_MERGE_HEAD_ERRORS = (
  'Cannot rebase onto multiple branches.',
  'Cannot merge multiple branches into empty head.',
  'Cannot fast-forward to multiple branches.',
)


def _is_multiple_merge_head_error(text: str) -> bool:
  return any(message in text for message in MULTIPLE_MERGE_HEAD_ERRORS)


def _valid_manifest(manifest: object) -> bool:
  if not isinstance(manifest, dict):
    return False
  return all(
    isinstance(entry, dict)
    and isinstance(entry.get('module'), str)
    and isinstance(entry.get('variable'), str)
    for entry in manifest.values()
  )


@dataclass
class GitPublisher:
  '''Commit and push generated import output to a git remote.'''

  repo_root: Path
  remote: str = 'origin'
  branch: str = 'main'

  def _raw_git(self, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
      ['git', '-C', str(self.repo_root), *arguments],
      capture_output=True,
      text=True,
      check=False,
    )

  def _index_lock_path(self) -> Path | None:
    completed = self._raw_git('rev-parse', '--git-path', 'index.lock')
    value = completed.stdout.strip()
    if completed.returncode != 0 or not value:
      return None
    path = Path(value)
    return path if path.is_absolute() else self.repo_root / path

  def _discard_stale_index_lock(self) -> bool:
    '''Remove an index lock abandoned by a killed git process.'''
    path = self._index_lock_path()
    if path is None or not path.is_file():
      return False
    try:
      age = time.time() - path.stat().st_mtime
    except OSError:
      return False
    if age < STALE_LOCK_SECONDS:
      return False
    try:
      path.unlink()
    except OSError:
      return False
    return True

  def _git(self, *arguments: str) -> subprocess.CompletedProcess[str]:
    completed = self._raw_git(*arguments)
    for attempt in range(LOCK_RETRIES):
      if completed.returncode == 0 or not _is_lock_error(completed.stderr):
        return completed
      if self._discard_stale_index_lock():
        completed = self._raw_git(*arguments)
        continue
      time.sleep(LOCK_RETRY_SECONDS * (attempt + 1))
      completed = self._raw_git(*arguments)
    return completed

  def _conflicts(self) -> bool:
    return bool(self._git('diff', '--name-only', '--diff-filter=U').stdout.strip())

  def _recover_conflict(self) -> None:
    if not self._conflicts():
      return
    self._git('rebase', '--abort')
    self._git('merge', '--abort')
    self._git('reset', '--hard', f'{self.remote}/{self.branch}')
    self._git('clean', '-fd')

  def pull_rebase(self) -> None:
    completed = self._git('pull', '--rebase', '--autostash', self.remote, self.branch)
    if completed.returncode == 0 or self._resolve_index_conflicts():
      return
    detail = completed.stderr.strip() or completed.stdout.strip()
    if _is_multiple_merge_head_error(detail):
      refreshed = self._git('fetch', self.remote, self.branch)
      if refreshed.returncode == 0:
        completed = self._git(
          'pull', '--rebase', '--autostash', self.remote, self.branch
        )
        if completed.returncode == 0 or self._resolve_index_conflicts():
          return
        detail = completed.stderr.strip() or completed.stdout.strip()
    self._recover_conflict()
    raise RuntimeError(f'git pull failed: {detail}')

  def pull_fast_forward(self) -> None:
    '''Fast-forward the checkout to upstream without touching local work.

    Used for the code repository, which the worker only reads: refusing to
    move when local commits exist keeps uncommitted or committed local edits
    from being discarded by conflict recovery.
    '''
    completed = self._git('pull', '--ff-only', self.remote, self.branch)
    if completed.returncode != 0:
      detail = completed.stderr.strip() or completed.stdout.strip()
      raise RuntimeError(f'git pull failed: {detail}')

  def revision(self) -> str | None:
    '''Return the checked-out revision, or None when unavailable.'''
    completed = self._git('rev-parse', 'HEAD')
    text = completed.stdout.strip()
    if completed.returncode != 0 or not text:
      return None
    return text

  def code_changed(self, base: str, head: str) -> bool:
    '''Return whether importer code differs between two revisions.'''
    if base == head:
      return False
    completed = self._git('diff', '--name-only', base, head, '--', *CODE_PATHS)
    if completed.returncode != 0:
      return True
    return bool(completed.stdout.strip())

  def _git_blob(self, revision: str, path: str) -> str | None:
    shown = self._git('show', f'{revision}:{path}')
    return shown.stdout if shown.returncode == 0 else None

  def _resolve_index_conflicts(self) -> bool:
    '''Resolve rebase conflicts in the generated package index files.

    Triage publishes package conversions to the same branch while import
    batches run, so both sides insert entries into the generated manifest and
    registry. Replay our manifest delta onto the upstream manifest and
    regenerate the registry instead of discarding the batch.
    '''
    unmerged = self._git('diff', '--name-only', '--diff-filter=U')
    if unmerged.returncode != 0:
      return False
    conflicted = {line.strip() for line in unmerged.stdout.splitlines() if line.strip()}
    allowed = {GENERATED_MANIFEST, GENERATED_REGISTRY}
    if not conflicted or not conflicted <= allowed:
      return False
    shown = {
      revision: self._git_blob(revision, GENERATED_MANIFEST)
      for revision in ('HEAD', 'REBASE_HEAD', 'REBASE_HEAD^')
    }
    if any(text is None for text in shown.values()):
      return False
    try:
      manifest = _merge_manifest(
        json.loads(shown['REBASE_HEAD^'] or ''),
        json.loads(shown['REBASE_HEAD'] or ''),
        json.loads(shown['HEAD'] or ''),
      )
      if not _valid_manifest(manifest):
        return False
      registry = nix_import._render_registry(manifest)
    except (KeyError, TypeError, ValueError):
      return False
    (self.repo_root / GENERATED_MANIFEST).write_text(
      json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    (self.repo_root / GENERATED_REGISTRY).write_text(registry, encoding='utf-8')
    staged = self._git('add', GENERATED_MANIFEST, GENERATED_REGISTRY)
    if staged.returncode != 0:
      return False
    environment = dict(os.environ, GIT_EDITOR='true')
    continued = subprocess.run(
      ['git', '-C', str(self.repo_root), 'rebase', '--continue'],
      capture_output=True,
      text=True,
      check=False,
      env=environment,
    )
    return continued.returncode == 0

  def publish(self, message: str) -> bool:
    targets = [
      path
      for path in ('imports', 'src/sods_packages')
      if (self.repo_root / path).exists()
    ]
    if not targets:
      return False
    added = self._git('add', *targets)
    if added.returncode != 0:
      raise RuntimeError(
        f'git add failed: {added.stderr.strip() or added.stdout.strip()}'
      )
    status = self._git('diff', '--cached', '--quiet')
    if status.returncode == 0:
      return False
    if status.returncode != 1:
      raise RuntimeError(
        f'git diff failed: {status.stderr.strip() or status.stdout.strip()}'
      )
    committed = self._git('commit', '-m', message)
    if committed.returncode != 0:
      raise RuntimeError(
        f'git commit failed: {committed.stderr.strip() or committed.stdout.strip()}'
      )
    pushed = self._git('push', self.remote, f'HEAD:{self.branch}')
    if pushed.returncode != 0:
      self.pull_rebase()
      pushed = self._git('push', self.remote, f'HEAD:{self.branch}')
    if pushed.returncode != 0:
      raise RuntimeError(
        f'git push failed: {pushed.stderr.strip() or pushed.stdout.strip()}'
      )
    return True


def _done_attrs(repo_root: Path, revision: str) -> set[str]:
  done: set[str] = set()
  manifest_path = repo_root / 'imports' / 'nix' / 'imported.json'
  if manifest_path.is_file():
    try:
      manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      manifest = {}
    if isinstance(manifest, dict):
      for entry in manifest.values():
        if (
          isinstance(entry, dict)
          and entry.get('nixpkgs_rev') == revision
          and isinstance(entry.get('attr'), str)
        ):
          done.add(entry['attr'])
          aliases = entry.get('aliases')
          if isinstance(aliases, list):
            done.update(item for item in aliases if isinstance(item, str))
  queue_dir = repo_root / 'imports' / 'queue' / 'nix'
  queued: list[dict[str, Any]] = []
  if queue_dir.is_dir():
    for path in sorted(queue_dir.glob('*.json')):
      try:
        entry = json.loads(path.read_text(encoding='utf-8'))
      except (OSError, ValueError):
        continue
      if (
        isinstance(entry, dict)
        and entry.get('nixpkgs_rev') == revision
        and isinstance(entry.get('attr'), str)
      ):
        queued.append(entry)
  # ``already-queued`` entries park sibling attributes behind the attribute
  # whose triage entry owns their repair.  Once that canonical entry leaves
  # triage (imported, aliased or retired) the sibling's failure cause may be
  # gone as well, so keeping it parked would drop the attribute for good.
  active_triage = {
    entry['attr']
    for entry in queued
    if entry.get('status', 'needs-triage') in ('needs-triage', 'needs-human')
  }
  for entry in queued:
    attr = entry['attr']
    if entry.get('status') == 'already-queued':
      canonical = entry.get('canonical')
      if isinstance(canonical, str) and canonical not in active_triage:
        continue
    done.add(attr)
    # A Nixpkgs alias and its canonical attribute slug to the same queue
    # file, so the importer overwrites that one entry with either name
    # depending on which candidate ran last.  Mark the canonical name done
    # too, otherwise the worker re-evaluates the other candidate on every
    # batch and commits the entry flipping back and forth.
    metadata = entry.get('metadata')
    alias = metadata.get('aliasOf') if isinstance(metadata, dict) else None
    if isinstance(alias, str) and alias:
      done.add(alias)
  try:
    blacklisted = nix_blacklist.load_blacklisted(repo_root)
  except ValueError:
    blacklisted = {}
  for attr, entry in blacklisted.items():
    if isinstance(entry, dict) and entry.get('nixpkgs_rev') == revision:
      done.add(attr)
  return done


def pending_attrs(repo_root: Path, attrs: list[str], revision: str) -> list[str]:
  '''Return candidate attrs without a current-revision outcome.'''
  done = _done_attrs(repo_root, revision)
  return [attr for attr in attrs if attr not in done]


def run_all(
  repo_root: Path,
  revision: str,
  attrs: list[str],
  *,
  batch_size: int = 25,
  max_batches: int = 0,
  metadata_dir: Path | None = None,
  publisher: GitPublisher | None = None,
  code_publisher: GitPublisher | None = None,
  output_repo: Path | None = None,
  nix_bin: str = 'nix',
  sleep_seconds: float = 0.0,
  out: TextIO = sys.stdout,
) -> int:
  '''Process pending attrs in batches until done or max_batches is reached.'''
  if batch_size < 1:
    raise ValueError('batch_size must be at least 1')
  if max_batches < 0:
    raise ValueError('max_batches must not be negative')
  output_root = output_repo if output_repo is not None else repo_root
  filters = nix_blacklist.load_filters(repo_root)
  nix_blacklist.prune_queue(output_root, filters)
  pending = pending_attrs(output_root, attrs, revision)
  print(
    f'nix-import-all: {len(attrs)} candidates, {len(pending)} pending',
    file=out,
  )
  batches = 0
  baseline = publisher.revision() if publisher is not None else None
  code_baseline = code_publisher.revision() if code_publisher is not None else None
  while pending and (max_batches == 0 or batches < max_batches):
    if publisher is not None:
      publisher.pull_rebase()
      current = publisher.revision()
      if (
        baseline is not None
        and current is not None
        and publisher.code_changed(baseline, current)
      ):
        raise CodeChanged(f'importer code changed {baseline[:9]}..{current[:9]}')
    if code_publisher is not None:
      code_publisher.pull_fast_forward()
      code_current = code_publisher.revision()
      if (
        code_baseline is not None
        and code_current is not None
        and code_publisher.code_changed(code_baseline, code_current)
      ):
        raise CodeChanged(
          f'importer code changed {code_baseline[:9]}..{code_current[:9]}'
        )
    batch = pending[:batch_size]
    pending = pending[batch_size:]
    results = nix_import.run_import(
      repo_root,
      batch,
      revision,
      output_repo=output_root,
      metadata_dir=metadata_dir,
      existing_names=frozenset(PACKAGES.keys()),
      nix_bin=nix_bin,
    )
    imported = sum(1 for result in results if result.imported)
    blacklisted = sum(1 for result in results if result.blacklisted)
    queued = len(results) - imported - blacklisted
    batches += 1
    batch_summary = f'{imported} imported, {queued} queued'
    if blacklisted:
      batch_summary += f', {blacklisted} blacklisted'
    print(
      f'nix-import-all: batch {batches}: {batch_summary} '
      f'({len(pending)} remaining)',
      file=out,
    )
    if publisher is not None:
      message = f'nix-import: batch {batches} ({imported} imported, {queued} queued)'
      if blacklisted:
        message = (
          f'nix-import: batch {batches} '
          f'({imported} imported, {queued} queued, {blacklisted} blacklisted)'
        )
      publisher.publish(message)
      current = publisher.revision()
      if current is not None:
        baseline = current
    if pending and sleep_seconds:
      time.sleep(sleep_seconds)
  if pending:
    print(
      f'nix-import-all: stopped after {batches} batches, ' f'{len(pending)} pending',
      file=out,
    )
  else:
    print('nix-import-all: all candidates processed', file=out)
  return 0


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--repo-root', default='.')
  parser.add_argument(
    '--output-repo',
    default=None,
    help='repository where generated modules/manifest/queue are written (default: --repo-root)',
  )
  parser.add_argument('--nixpkgs-rev', default=None)
  parser.add_argument('--nixpkgs-rev-file', default='imports/nix/nixpkgs.rev')
  parser.add_argument('--batch-size', type=int, default=25)
  parser.add_argument('--max-batches', type=int, default=0)
  parser.add_argument('--sleep', type=float, default=0.0)
  parser.add_argument(
    '--attrs-file',
    default=None,
    help='read candidate attr paths from this file instead of enumerating Nixpkgs',
  )
  parser.add_argument('--metadata-dir', default=None)
  parser.add_argument(
    '--nix-bin',
    default='nix',
    help='nix executable or wrapper (for example tools/nix-docker)',
  )
  parser.add_argument('--publish', action='store_true')
  parser.add_argument('--remote', default='origin')
  parser.add_argument('--branch', default='main')
  arguments = parser.parse_args(argv)
  repo_root = Path(arguments.repo_root).resolve()
  output_root = (
    Path(arguments.output_repo).resolve()
    if arguments.output_repo is not None
    else repo_root
  )
  try:
    revision = nix_import._read_rev(
      repo_root, arguments.nixpkgs_rev, arguments.nixpkgs_rev_file
    )
    if arguments.attrs_file is not None:
      attrs_path = Path(arguments.attrs_file)
      if not attrs_path.is_absolute():
        attrs_path = repo_root / attrs_path
      attrs = nix_import._read_targets(attrs_path)
    else:
      attrs = list_nixpkgs_packages(
        revision, repo_root=repo_root, nix_bin=arguments.nix_bin
      )
  except (OSError, ValueError, SodsError) as error:
    print(f'nix-import-all: {error}', file=sys.stderr)
    return 2
  metadata_dir = (
    Path(arguments.metadata_dir).resolve()
    if arguments.metadata_dir is not None
    else None
  )
  publisher = (
    GitPublisher(output_root, remote=arguments.remote, branch=arguments.branch)
    if arguments.publish
    else None
  )
  code_publisher = (
    GitPublisher(repo_root, remote=arguments.remote, branch=arguments.branch)
    if arguments.publish and output_root != repo_root
    else None
  )
  try:
    while True:
      try:
        return run_all(
          repo_root,
          revision,
          attrs,
          batch_size=arguments.batch_size,
          max_batches=arguments.max_batches,
          metadata_dir=metadata_dir,
          publisher=publisher,
          code_publisher=code_publisher,
          output_repo=output_root,
          nix_bin=arguments.nix_bin,
          sleep_seconds=arguments.sleep,
        )
      except CodeChanged as change:
        print(f'nix-import-all: {change}; restarting', file=sys.stderr)
        sys.stdout.flush()
        sys.stderr.flush()
        os.execv(sys.executable, [sys.executable, *sys.argv])
  except (OSError, RuntimeError, SodsError, ValueError) as error:
    print(f'nix-import-all: {error}', file=sys.stderr)
    return 1


if __name__ == '__main__':
  raise SystemExit(main())
