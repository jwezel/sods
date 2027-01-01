#!/usr/bin/env python3
'''Triage queued Nix packages with Hermes and validate the fixes.'''

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TRIAGE_ROOT = Path('/home/j/sods-import/triage')
DEFAULT_TEMPLATE = REPO_ROOT / 'contrib' / 'hermes' / 'nix-triage-prompt.md'
GENERATED_MANIFEST = 'imports/nix/imported.json'
GENERATED_REGISTRY = 'src/sods_packages/__init__.py'
# Hermes aborts a chat session immediately when context compression is paused
# after a failed compression attempt.  That is a transient runtime condition,
# not a package failure, so the runner retries before an attempt is counted.
TRANSIENT_HERMES_MARKERS = ('context compression is temporarily paused',)
HERMES_TRANSIENT_RETRIES = 3
HERMES_RETRY_DELAY_SECONDS = 15.0
# The triage store is a build cache: every validated package leaves its
# outputs, unpacked sources and dependencies behind without a garbage
# collection root, so the directory only grows.  A full disk stops both the
# importer worker and triage, so collect the cache when the filesystem runs
# low.  Pruning on every session would discard the dependency reuse that keeps
# later sessions inside the time budget, hence a free-space trigger.  The
# rest of the disk can also hold free space permanently below the threshold
# (other workloads grow), in which case every session would collect a store
# that has barely regrown, wiping the dependency cache each time.  The last
# collection's free-space baseline therefore gates the next one: collect
# again only once that much space has been consumed since, so collections
# stay bounded while consuming the disk in steps.
STORE_MIN_FREE_BYTES = 20 * 1024**3
STORE_GC_RETRIGGER_BYTES = 2 * 1024**3
STORE_GC_STATE_FILENAME = 'store-gc.json'
# The build engine removes its ``sods-build-*`` workspace in a ``finally``
# block, so a build killed mid-flight (session timeout, agent cancel, unit
# stop) leaves the unpacked sources and temp files behind.  These abandoned
# trees cost gigabytes each; left in the temp directory they consume the free
# space that keeps the build store alive, so the next session collects the
# whole store and rebuilds every dependency from scratch.  A live build keeps
# its workspace mtime current, hence the age threshold: longer than a whole
# session, so no running build is touched.
STALE_BUILD_DIR_AGE_SECONDS = 2 * 3600
BUILD_DIR_PREFIX = 'sods-build-'
# A killed build also leaks the ``sods-origin-*`` temp tree of an unpacked
# download origin, and a killed validation test run leaks the ``garbage-*``
# bases pytest renames aside (it only deletes them when the run completes).
# Neither tool ever collects those leftovers, so they grow by gigabytes per
# day and starve the build store the same way abandoned workspaces do.  The
# same age threshold protects any live run.
ORIGIN_DIR_PREFIX = 'sods-origin-'
PYTEST_TEMP_PREFIX = 'pytest-of-'
PYTEST_GARBAGE_PREFIX = 'garbage-'
# The build engine stages every output under ``<store>/.sods-output-<uuid>``
# and renames it into its final store path only when the build succeeds.  A
# build killed mid-flight skips its cleanup and leaves the partly built tree in
# the store directory, where the store's garbage collection never looks because
# it only deletes registered paths.  Those trees accumulate over sessions
# exactly like abandoned workspaces, so collect them with the same age guard.
OUTPUT_STAGING_PREFIX = '.sods-output-'
# A failed triage session leaves its main-repo and package fixes uncommitted
# in the working tree while the failure path resets both checkouts to upstream
# main.  Preserving those changes as a patch lets the next attempt for the same
# attr continue from them instead of rediscovering every importer fix.  Only
# queue state is excluded: the harness owns queue entries and restores them
# from upstream when a session fails.  The size cap guards against an
# accidental untracked build artifact in the checkout.
PRESERVED_PATCH_MAX_BYTES = 8 * 1024 * 1024
PRESERVED_EXCLUDED_PATHS = ('imports/queue',)
# A session runs these steps in sequence, so its worst-case wall time is their
# sum.  The systemd unit's TimeoutStartSec must cover that sum: a unit killed
# mid-session loses the triage result and, since the failure is recorded only
# after validation, leaves the queue entry untouched so the next timer fires at
# it again.  Keep the unit in sync with these budgets (see the unit test).
# SESSION_TIMEOUT_SECONDS covers the Hermes session including its transient
# retries, which share one deadline.  It must fit at least two of the
# maximum-length foreground commands the unit allows (two build windows): a
# dependency-chain `sods build` is killed at the raised foreground cap, keeps
# the outputs it already built in the store, and the session needs a second
# window to re-run the same command and finish the chain.  With a budget only
# slightly above one command timeout, every long chain died at the budget
# mid-build and the next session restarted it from the same point.
STORE_PRUNE_TIMEOUT_SECONDS = 900
IMPORT_RETRY_TIMEOUT_SECONDS = 900
BUILD_VALIDATION_TIMEOUT_SECONDS = 1800
TEST_VALIDATION_TIMEOUT_SECONDS = 1200
SESSION_TIMEOUT_SECONDS = 3900
# When the validation build rejects a session's claimed package, its output is
# the only explanation for the failure.  Keep the tail of that output (or the
# timeout/launch reason) next to the outcome so the queue entry can record why
# the build did not validate instead of a generic message.
VALIDATION_DETAIL_FILE = 'validation-failure.log'
VALIDATION_DETAIL_CHARS = 1200
WORST_CASE_SESSION_SECONDS = (
  STORE_PRUNE_TIMEOUT_SECONDS
  + IMPORT_RETRY_TIMEOUT_SECONDS
  + SESSION_TIMEOUT_SECONDS
  + BUILD_VALIDATION_TIMEOUT_SECONDS
  + TEST_VALIDATION_TIMEOUT_SECONDS
)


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


def _render_registry(manifest: dict[str, Any]) -> str:
  '''Render the generated package registry without importing SODS.

  Rebase conflict resolution runs while the checked-out generated registry
  still contains conflict markers; importing ``nix_import`` would load the
  SODS package tree and execute that broken file during package-set discovery.
  '''
  tools_dir = str(Path(__file__).resolve().parent)
  if tools_dir not in sys.path:
    sys.path.insert(0, tools_dir)
  import nix_registry

  return nix_registry.render_registry(manifest)


def _record_target_alias(packages_repo: Path, attr: str, package: str) -> bool:
  '''Record a triaged attr as an alias of the package that provides it.

  A triage session can resolve a queued attr to a package that is already in
  the manifest under another attribute (for example ``electron`` building the
  already-imported ``electron-bin`` package).  The importer marks an attr as
  done only when it is a manifest attribute or alias, so without this alias
  the worker queues the attr again after every successful session and triage
  resolves it forever.
  '''
  manifest_path = packages_repo / GENERATED_MANIFEST
  try:
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return False
  if not isinstance(manifest, dict):
    return False
  entry = manifest.get(package)
  if not isinstance(entry, dict) or entry.get('attr') == attr:
    return False
  aliases = entry.get('aliases')
  if not isinstance(aliases, list):
    aliases = []
  if attr in aliases:
    return False
  entry['aliases'] = sorted([*aliases, attr])
  manifest_path.write_text(
    json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
  )
  return True


@dataclass
class QueueEntry:
  path: Path
  attr: str
  data: dict[str, Any]


@dataclass
class TriagePaths:
  root: Path
  sods_repo: Path
  packages_repo: Path
  venv: Path
  store: Path
  db: Path
  log_dir: Path
  outcome_file: Path
  prompt_file: Path
  hermes_log: Path

  @classmethod
  def for_root(cls, root: Path) -> TriagePaths:
    return cls(
      root=root,
      sods_repo=root / 'sods',
      packages_repo=root / 'sods-packages',
      venv=root / 'venv',
      store=root / 'store',
      db=root / 'state' / 'db' / 'db.sqlite',
      log_dir=root / 'logs' / 'builds',
      outcome_file=root / 'outcome.json',
      prompt_file=root / 'prompt.md',
      hermes_log=root / 'logs' / 'hermes.log',
    )

  @property
  def queue_dir(self) -> Path:
    return self.packages_repo / 'imports' / 'queue' / 'nix'

  @property
  def validation_detail_file(self) -> Path:
    '''Tail of the failing validation build kept for the queue entry.'''
    return self.root / VALIDATION_DETAIL_FILE

  @property
  def preserved_dir(self) -> Path:
    return self.root / 'preserved'

  @property
  def store_gc_state_file(self) -> Path:
    return self.root / 'state' / STORE_GC_STATE_FILENAME


def _split_patch_sections(patch_text: str) -> list[str]:
  '''Split a unified git diff into its per-file sections.

  Every section starts with a ``diff --git`` header at the beginning of a
  line; added or removed content lines always carry a prefix character, so a
  file body can never be mistaken for a header.
  '''
  sections: list[str] = []
  current: list[str] = []
  for line in patch_text.splitlines(keepends=True):
    if line.startswith('diff --git ') and current:
      sections.append(''.join(current))
      current = []
    current.append(line)
  if current:
    sections.append(''.join(current))
  return sections


def _patch_section_label(section: str) -> str:
  '''Return the ``b/`` path of a patch section for diagnostic output.'''
  header = section.splitlines()[0] if section else ''
  marker = ' b/'
  if marker in header:
    return header.split(marker, 1)[1]
  return header


class GitPublisher:
  def __init__(
    self, repo_root: Path, remote: str = 'origin', branch: str = 'main'
  ) -> None:
    self.repo_root = repo_root
    self.remote = remote
    self.branch = branch

  def _git(self, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
      ['git', '-C', str(self.repo_root), *arguments],
      capture_output=True,
      text=True,
      check=False,
    )

  def _rebase_in_progress(self) -> bool:
    git_dir = self._git('rev-parse', '--absolute-git-dir')
    if git_dir.returncode != 0:
      return False
    root = Path(git_dir.stdout.strip())
    return any((root / name).exists() for name in ('rebase-merge', 'rebase-apply'))

  def sync(self) -> None:
    # A publish that crashed during conflict resolution leaves the checkout in
    # a rebase; a hard reset keeps that state and the next pull --rebase fails
    # with "rebase in progress" before it merges anything.
    if self._rebase_in_progress():
      self._git('rebase', '--abort')
    fetched = self._git('fetch', self.remote, self.branch)
    if fetched.returncode != 0:
      raise RuntimeError(
        f'git fetch failed in {self.repo_root}: {fetched.stderr.strip()}'
      )
    reset = self._git('reset', '--hard', f'{self.remote}/{self.branch}')
    if reset.returncode != 0:
      raise RuntimeError(
        f'git reset failed in {self.repo_root}: {reset.stderr.strip()}'
      )
    cleaned = self._git('clean', '-fd')
    if cleaned.returncode != 0:
      raise RuntimeError(
        f'git clean failed in {self.repo_root}: {cleaned.stderr.strip()}'
      )

  def preserve_uncommitted(
    self,
    destination: Path,
    *,
    exclude: tuple[str, ...] = PRESERVED_EXCLUDED_PATHS,
    max_bytes: int = PRESERVED_PATCH_MAX_BYTES,
  ) -> Path | None:
    '''Save the checkout's uncommitted changes (new files included) as a patch.

    Untracked files are staged so new tests and generated package modules end
    up in the patch; files ignored by git stay out.  Returns the patch path, or
    None when the checkout is clean or the diff exceeds ``max_bytes``.
    '''
    pathspecs = ['.', *(f':(exclude){path}' for path in exclude)]
    added = self._git('add', '-A', '--', *pathspecs)
    if added.returncode != 0:
      return None
    diff = self._git('diff', '--cached', '--binary')
    self._git('reset', '--quiet')
    if diff.returncode != 0 or not diff.stdout.strip():
      return None
    if len(diff.stdout) > max_bytes:
      return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(diff.stdout, encoding='utf-8')
    return destination

  def _apply_patch_text(
    self, text: str, mode: tuple[str, ...] = ()
  ) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
      ['git', '-C', str(self.repo_root), 'apply', '--whitespace=nowarn', *mode, '-'],
      input=text,
      capture_output=True,
      text=True,
      check=False,
    )

  def _reset_checkout(self) -> None:
    self._git('reset', '--hard')
    self._git('clean', '-fd')

  def _apply_preserved_section(self, section: str) -> bool:
    for mode in ((), ('--3way',)):
      applied = self._apply_patch_text(section, mode)
      if applied.returncode == 0:
        return True
      self._reset_checkout()
    return False

  def apply_preserved(self, patch: Path) -> bool:
    '''Re-apply a preserved patch to a clean checkout; return True on success.

    A plain apply restores context-exact changes; ``--3way`` falls back to
    merging against the patch's recorded blob ids when upstream main moved in
    the meantime.  When the patch no longer applies as a whole -- typically
    because a generated bookkeeping file such as ``imports/nix/imported.json``
    moved on while the entry waited in the queue -- the per-file sections are
    applied one at a time and the ones that still conflict are skipped, so a
    stale bookkeeping hunk cannot discard the session's package and importer
    fixes.  A failed apply leaves no partial state behind.
    '''
    if not patch.is_file():
      return False
    text = patch.read_text(encoding='utf-8')
    for mode in ((), ('--3way',)):
      if self._apply_patch_text(text, mode).returncode == 0:
        return True
      self._reset_checkout()
    sections = _split_patch_sections(text)
    if len(sections) < 2:
      return False
    applied: list[str] = []
    skipped: list[str] = []
    for section in sections:
      if self._apply_preserved_section(section):
        applied.append(section)
        continue
      skipped.append(_patch_section_label(section))
      # A failed section resets the checkout to HEAD, dropping the sections
      # restored before it; re-apply those to keep the partial restore intact.
      reapplied: list[str] = []
      for previous in applied:
        if self._apply_preserved_section(previous):
          reapplied.append(previous)
      applied = reapplied
    if not applied:
      return False
    print(
      f'triage: restored {len(applied)} of {len(sections)} files from '
      f'{patch.name}; skipped {", ".join(skipped)}'
    )
    return True

  def publish(self, message: str) -> bool:
    added = self._git('add', '-A')
    if added.returncode != 0:
      raise RuntimeError(f'git add failed in {self.repo_root}: {added.stderr.strip()}')
    status = self._git('diff', '--cached', '--quiet')
    if status.returncode == 0:
      return False
    if status.returncode != 1:
      raise RuntimeError(
        f'git diff failed in {self.repo_root}: {status.stderr.strip()}'
      )
    committed = self._git('commit', '-m', message)
    if committed.returncode != 0:
      raise RuntimeError(
        f'git commit failed in {self.repo_root}: {committed.stderr.strip()}'
      )
    for _ in range(3):
      pushed = self._git('push', self.remote, f'HEAD:{self.branch}')
      if pushed.returncode == 0:
        return True
      rebased = self._git('pull', '--rebase', '--autostash', self.remote, self.branch)
      if rebased.returncode != 0 and not self._resolve_index_conflicts():
        self._git('rebase', '--abort')
        raise RuntimeError(
          f'git push/rebase failed in {self.repo_root}: {pushed.stderr.strip()}'
        )
    raise RuntimeError(f'git push failed after retries in {self.repo_root}')

  def _git_blob(self, revision: str, path: str) -> str | None:
    shown = self._git('show', f'{revision}:{path}')
    return shown.stdout if shown.returncode == 0 else None

  def _resolve_index_conflicts(self) -> bool:
    '''Resolve rebase conflicts in the generated package index files.

    The import worker publishes batches to the same branch while triage runs,
    so both sides insert entries into the generated manifest and registry.
    Replay our manifest delta onto the upstream manifest and regenerate the
    registry instead of discarding the triage result.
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
    except ValueError:
      return False
    (self.repo_root / GENERATED_MANIFEST).write_text(
      json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    (self.repo_root / GENERATED_REGISTRY).write_text(
      _render_registry(manifest), encoding='utf-8'
    )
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


def select_next_entry(queue_dir: Path, *, max_attempts: int = 3) -> QueueEntry | None:
  '''Select the least-attempted, least-recently attempted queue entry.

  ``attempts`` alone does not spread work across entries whose sessions keep
  ending ``incomplete``: their count saturates below ``max_attempts``, so the
  alphabetically first entry would be selected on every tick and starve the
  rest.  Ordering saturated entries by their last attempt time rotates them.

  An entry whose last attempt ended ``incomplete`` carries a ``resume`` flag
  (see ``record_failure``) and is selected ahead of the rotation: the next
  session continues the interrupted build with the same recipe hashes, so the
  built dependency closure stays valid.  Interleaving another package's recipe
  edits changes the shared base derivations (python3, glibc, ...) and forces
  rebuilding the whole chain for a few minutes of progress each time.
  '''
  candidates: list[QueueEntry] = []
  if not queue_dir.is_dir():
    return None
  for path in sorted(queue_dir.glob('*.json')):
    try:
      data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      continue
    if not isinstance(data, dict) or not isinstance(data.get('attr'), str):
      continue
    if data.get('status') != 'needs-triage':
      continue
    attempts = data.get('attempts', 0)
    if not isinstance(attempts, int) or attempts >= max_attempts:
      continue
    candidates.append(QueueEntry(path=path, attr=data['attr'], data=data))
  if not candidates:
    return None
  return sorted(
    candidates,
    key=lambda entry: (
      int(entry.data.get('attempts', 0)),
      0 if entry.data.get('resume') is True else 1,
      str(entry.data.get('last_triage_at') or ''),
      entry.path.name,
    ),
  )[0]


def _utc_timestamp() -> str:
  return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def record_failure(
  entry: QueueEntry,
  error: str,
  max_attempts: int,
  *,
  terminal: bool = False,
  incomplete: bool = False,
  status: str | None = None,
) -> dict[str, Any]:
  '''Record a failed triage attempt; ``terminal`` retires the entry at once.

  A ``needs-human`` outcome is the triage session's definitive conclusion that
  the package cannot be built within budget (source-less recipe, unsupported
  build system, graph above the importer limit).  Retrying it only repeats the
  same conclusion in fresh sessions, so such entries become ``needs-human``
  immediately instead of consuming the remaining attempts.

  A session can also confirm one of the importer's terminal classifications
  (a Nix build hook ``not-a-package``, an unfetchable ``source-unavailable``
  source, an ``unsupported-platform``, ...).  ``status`` records that exact
  status so the entry leaves the triage loop the same way an importer retry
  reclassification would.

  An ``incomplete`` outcome is the opposite: the session ran out of budget
  while the package still looked buildable, and its preserved changes plus the
  warm build store carry over to the retry.  It must therefore never spend the
  last attempt and retire a buildable package as ``needs-human``; ``attempts``
  saturates one below ``max_attempts`` so the entry stays selectable while
  still sorting behind entries that failed fewer times.  The attempt time is
  recorded so saturated entries rotate instead of the alphabetically first
  one being retried forever.

  The first ``incomplete`` attempt arms the ``resume`` flag so the next
  session continues that same entry with its warm build closure; the second
  clears it again and hands the turn back to the rotation, so a build that
  never fits the session budget still cannot starve the other entries.
  '''
  data = dict(entry.data)
  attempts = data.get('attempts', 0)
  attempts = attempts + 1 if isinstance(attempts, int) else 1
  if incomplete:
    attempts = min(attempts, max(0, max_attempts - 1))
  data['attempts'] = attempts
  data['last_triage_error'] = error[:2000]
  data['last_triage_at'] = _utc_timestamp()
  if status is not None:
    data['status'] = status
    data.pop('resume', None)
  elif terminal or attempts >= max_attempts:
    data['status'] = 'needs-human'
    data.pop('resume', None)
  elif incomplete:
    data['resume'] = not bool(data.get('resume'))
  else:
    data.pop('resume', None)
  entry.path.write_text(
    json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8'
  )
  return data


_TRIAGE_QUEUE_STATUSES = frozenset(('needs-triage', 'needs-human'))

# Terminal statuses the importer writes for attrs that leave the triage loop
# without producing a package (build hooks, unsupported platforms, unfetchable
# sources, duplicates, provided names, attrs missing from Nixpkgs).  A triage
# session that confirms one of them reports it as the outcome status.
_TERMINAL_IMPORT_STATUSES = frozenset(
  (
    'already-provided',
    'already-queued',
    'not-a-package',
    'source-unavailable',
    'unknown-attribute',
    'unsupported-platform',
  )
)


def _queue_reclassification(path: Path, original_queue: str) -> str | None:
  '''Return the terminal import status the importer wrote for a queued attr.

  A fresh importer run can resolve a queued failure without producing a
  package: the attr may now classify as a Nix build hook (``not-a-package``),
  an unsupported host platform, an unfetchable source (``source-unavailable``)
  or a duplicate of another queue entry (``already-queued``).  Such entries
  leave the triage loop, so the importer's updated entry must be kept instead
  of being reverted and handed to a Hermes session that can only rediscover
  the same classification.
  '''
  if not path.is_file():
    return None
  try:
    text = path.read_text(encoding='utf-8')
  except OSError:
    return None
  if text == original_queue:
    return None
  try:
    data = json.loads(text)
  except ValueError:
    return None
  if not isinstance(data, dict):
    return None
  status = data.get('status')
  if not isinstance(status, str) or status in _TRIAGE_QUEUE_STATUSES:
    return None
  return status


def _queue_entry_text(data: dict[str, Any]) -> str:
  return json.dumps(data, indent=2, sort_keys=True) + '\n'


def _read_queue_entry(path: Path) -> dict[str, Any] | None:
  try:
    data = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return None
  return data if isinstance(data, dict) else None


def _entry_after_import_retry(
  original: dict[str, Any],
  *,
  retried_package: str | None,
  refreshed: dict[str, Any] | None,
) -> dict[str, Any]:
  '''Carry the importer retry's outcome into the restored queue entry.

  The queued error describes the failure that queued the attr, which goes
  stale once a systemic importer fix lands: the retry re-evaluates the attr
  with the current importer and either converts it (so only the build fails)
  or reports a different failure.  Restoring the original entry verbatim
  would hand that outdated error to the triage session, sending it after an
  already-fixed bug.  Keep the harness bookkeeping (attempts,
  last_triage_error, revision) and adopt the fresh error and metadata.
  '''
  data = dict(original)
  if retried_package:
    attr = original.get('attr')
    label = attr if isinstance(attr, str) and attr else 'package'
    data['error'] = (
      f'{label}: importer retry converts it to {retried_package}, '
      'but build validation failed'
    )
    return data
  if not isinstance(refreshed, dict):
    return data
  error = refreshed.get('error')
  if isinstance(error, str) and error:
    data['error'] = error
  if 'metadata' in refreshed:
    data['metadata'] = refreshed['metadata']
  return data


# Queue fields the importer retry refreshes from the current importer's
# re-evaluation of the attr (fresh failure message, build system, metadata).
_QUEUE_REFRESHED_FIELDS = ('error', 'metadata', 'nixpkgs_rev')


def _restore_refreshed_entry_fields(
  current: dict[str, Any],
  original: dict[str, Any],
  refreshed: dict[str, Any],
) -> dict[str, Any]:
  '''Re-apply queue fields lost when the failed session reset the checkout.

  The importer retry rewrites the queue entry before the session runs, but a
  failed session resets the checkout to upstream main (``imports/queue`` is
  excluded from the preserved patch), discarding that uncommitted write.
  Recording the failure from the reset entry would store the stale error and
  metadata the retry just replaced and hand them to the next session.  Only
  fields still at their original value are restored, so an entry the session
  itself published wins.
  '''
  merged = dict(current)
  for key in _QUEUE_REFRESHED_FIELDS:
    if key not in refreshed:
      continue
    if current.get(key) == original.get(key) and refreshed[key] != original.get(key):
      merged[key] = refreshed[key]
  return merged


def _import_retry_can_help(data: dict[str, Any]) -> bool:
  '''Return False when re-running the importer cannot clear the queued error.

  Packages above the importer's dependency graph limit stay above it: the
  limit is a deliberate completeness bound, not a bug to work around.  An
  importer retry on them only burns the nix eval timeout on a graph that is
  rejected again, delaying the session that has to build a compact package
  or record a needs-human outcome.
  '''
  error = data.get('error')
  if isinstance(error, str) and 'dependency graph has ' in error and '(limit ' in error:
    return False
  return True


def _prompt_queue_entry(data: dict[str, Any]) -> dict[str, Any]:
  '''Return the queue entry with its dependency graph reduced to a summary.

  Queue entries for large packages embed multi-megabyte dependency graphs;
  inlining them in the Hermes prompt exhausts the model context.  The full
  graph remains available in the queue file for targeted inspection.
  '''
  metadata = data.get('metadata')
  if not isinstance(metadata, dict):
    return data
  graph = metadata.get('dependencyGraph')
  if not isinstance(graph, dict):
    return data
  return {
    **data,
    'metadata': {
      **metadata,
      'dependencyGraph': {'nodeCount': len(graph), 'omitted': True},
    },
  }


def build_prompt(entry: QueueEntry, triage_root: Path, template: str) -> str:
  replacements = {
    '{{ATTR}}': entry.attr,
    '{{QUEUE_FILE}}': str(entry.path),
    '{{QUEUE_JSON}}': json.dumps(
      _prompt_queue_entry(entry.data), indent=2, sort_keys=True
    ),
    '{{TRIAGE_ROOT}}': str(triage_root),
    '{{SODS_REPO}}': str(triage_root / 'sods'),
    '{{PACKAGES_REPO}}': str(triage_root / 'sods-packages'),
    '{{VENV}}': str(triage_root / 'venv'),
    '{{OUTCOME_FILE}}': str(triage_root / 'outcome.json'),
  }
  text = template
  for key, value in replacements.items():
    text = text.replace(key, value)
  return text


def _hermes_output_since(path: Path, offset: int) -> str:
  try:
    with path.open('rb') as handle:
      handle.seek(offset)
      return handle.read().decode('utf-8', 'replace')
  except OSError:
    return ''


def _is_transient_hermes_abort(output: str) -> bool:
  lowered = output.lower()
  return any(marker in lowered for marker in TRANSIENT_HERMES_MARKERS)


def _default_hermes_runner(paths: TriagePaths, hermes_bin: str, timeout: int) -> int:
  paths.hermes_log.parent.mkdir(parents=True, exist_ok=True)
  command = [
    hermes_bin,
    'chat',
    '--query-file',
    str(paths.prompt_file),
    '--skills',
    'sods-nix-triage',
    '--in',
    str(paths.root),
    '--oneshot',
    '--quiet',
    '--yolo',
    '--max-turns',
    '120',
    '--run-budget',
  ]
  # Transient retries must fit inside the single session budget: the systemd
  # unit's TimeoutStartSec covers one SESSION_TIMEOUT_SECONDS, so giving every
  # retry a fresh timeout (and Hermes a fresh --run-budget) would let the unit
  # kill the session before the outcome is recorded.  Each attempt receives the
  # remaining budget, and the earlier attempts' progress stays in the worktrees.
  deadline = time.monotonic() + timeout
  status = 1
  for attempt in range(HERMES_TRANSIENT_RETRIES):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
      return 124
    arguments = [*command, str(max(60, int(remaining) - 60))]
    offset = paths.hermes_log.stat().st_size if paths.hermes_log.exists() else 0
    try:
      with paths.hermes_log.open('a', encoding='utf-8') as log:
        completed = subprocess.run(
          arguments,
          stdout=log,
          stderr=subprocess.STDOUT,
          check=False,
          timeout=remaining,
        )
      status = completed.returncode
    except subprocess.TimeoutExpired:
      return 124
    except OSError as error:
      paths.hermes_log.write_text(f'hermes launch error: {error}\n', encoding='utf-8')
      return 127
    if status == 0:
      return 0
    if not _is_transient_hermes_abort(_hermes_output_since(paths.hermes_log, offset)):
      return status
    if attempt + 1 < HERMES_TRANSIENT_RETRIES:
      remaining = deadline - time.monotonic()
      if remaining <= 0:
        return status
      time.sleep(min(HERMES_RETRY_DELAY_SECONDS, remaining))
  return status


def _default_import_retrier(paths: TriagePaths, attr: str) -> str | None:
  '''Re-run the importer for one queued attr and return the package it imported.

  Systemic importer fixes land in the main repository while existing queue
  entries still describe the earlier failure.  Retrying the importer first
  converts those stale entries without spending a triage session; a failed
  retry returns ``None`` and the queue entry is left to the triage agent.
  '''
  python = paths.venv / 'bin' / 'python'
  importer = paths.sods_repo / 'tools' / 'nix_import.py'
  if not python.is_file() or not importer.is_file():
    return None
  targets_file = paths.root / 'retry-targets.txt'
  try:
    targets_file.parent.mkdir(parents=True, exist_ok=True)
    targets_file.write_text(f'{attr}\n', encoding='utf-8')
  except OSError:
    return None
  command = [
    str(python),
    str(importer),
    '--repo-root',
    str(paths.sods_repo),
    '--output-repo',
    str(paths.packages_repo),
    '--targets',
    str(targets_file),
    '--nix-bin',
    str(paths.sods_repo / 'tools' / 'nix-docker'),
    '--nixpkgs-rev-file',
    'imports/nix/nixpkgs.rev',
  ]
  try:
    completed = subprocess.run(
      command,
      cwd=paths.sods_repo,
      capture_output=True,
      text=True,
      check=False,
      timeout=IMPORT_RETRY_TIMEOUT_SECONDS,
    )
  except (OSError, subprocess.TimeoutExpired):
    return None
  if completed.returncode != 0:
    return None
  manifest_path = paths.packages_repo / 'imports' / 'nix' / 'imported.json'
  try:
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return None
  if not isinstance(manifest, dict):
    return None
  for name, entry in manifest.items():
    if not isinstance(name, str) or not isinstance(entry, dict):
      continue
    if entry.get('attr') == attr or attr in entry.get('aliases', ()):
      return name
  return None


def _write_validation_detail(paths: TriagePaths, text: str) -> None:
  '''Record or clear the reason the last validation build was rejected.'''
  path = paths.validation_detail_file
  detail = text.strip()
  try:
    if detail:
      path.write_text(detail[-VALIDATION_DETAIL_CHARS:], encoding='utf-8')
    elif path.exists():
      path.unlink()
  except OSError:
    pass


def _validation_failure_detail(paths: TriagePaths) -> str:
  try:
    detail = paths.validation_detail_file.read_text(encoding='utf-8').strip()
  except OSError:
    return ''
  return detail[-VALIDATION_DETAIL_CHARS:]


def _claimed_build_failure(
  paths: TriagePaths, package: str, build_validated: bool
) -> str:
  '''Name why a session's claimed build was rejected.

  The validator's output used to be discarded, so the queue entry only said
  "hermes failed (exit 0) or build validation failed" and the next session had
  to rediscover the cause from scratch.  Carry the failing build's tail (or
  name the offline suite as the failing step) into the entry's error instead.
  '''
  if not build_validated:
    detail = _validation_failure_detail(paths)
    message = f'build validation failed for {package}'
    return f'{message}: {detail}' if detail else message
  return f'offline test suite failed after validating {package}'


def _default_validator(paths: TriagePaths, package: str) -> bool:
  paths.log_dir.mkdir(parents=True, exist_ok=True)
  command = [
    str(paths.venv / 'bin' / 'sods'),
    'build',
    '--store-dir',
    str(paths.store),
    '--db',
    str(paths.db),
    '--log-dir',
    str(paths.log_dir),
    package,
  ]
  try:
    completed = subprocess.run(
      command,
      cwd=paths.packages_repo,
      capture_output=True,
      text=True,
      check=False,
      timeout=BUILD_VALIDATION_TIMEOUT_SECONDS,
    )
  except subprocess.TimeoutExpired:
    _write_validation_detail(
      paths, f'sods build {package} timed out after {BUILD_VALIDATION_TIMEOUT_SECONDS}s'
    )
    return False
  except OSError as error:
    _write_validation_detail(paths, f'sods build {package} did not start: {error}')
    return False
  if completed.returncode == 0:
    _write_validation_detail(paths, '')
    return True
  output = '\n'.join(part for part in (completed.stdout, completed.stderr) if part)
  _write_validation_detail(
    paths, f'sods build {package} exited {completed.returncode}\n{output}'
  )
  return False


def _default_test_validator(paths: TriagePaths) -> bool:
  command = [
    str(paths.venv / 'bin' / 'python'),
    '-m',
    'pytest',
    '-q',
    '-m',
    'not network',
    '--ignore=tests/lang/test_hashseed.py',
  ]
  try:
    completed = subprocess.run(
      command,
      cwd=paths.sods_repo,
      capture_output=True,
      text=True,
      check=False,
      timeout=TEST_VALIDATION_TIMEOUT_SECONDS,
    )
  except (OSError, subprocess.TimeoutExpired):
    return False
  return completed.returncode == 0


def _read_outcome(path: Path) -> dict[str, Any] | None:
  try:
    data = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return None
  return data if isinstance(data, dict) else None


def _free_bytes(path: Path) -> int:
  probe = path
  while not probe.exists() and probe != probe.parent:
    probe = probe.parent
  try:
    return shutil.disk_usage(probe).free
  except OSError:
    return 0


def _store_gc_baseline(paths: TriagePaths) -> int | None:
  '''Return the free-space level reached by the last successful collection.'''
  try:
    data = json.loads(paths.store_gc_state_file.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return None
  if not isinstance(data, dict):
    return None
  free = data.get('free_after')
  return free if isinstance(free, int) and free > 0 else None


def _record_store_gc_baseline(paths: TriagePaths) -> None:
  '''Persist the free-space level of a collection for the retrigger gate.'''
  state = {'free_after': _free_bytes(paths.store)}
  try:
    paths.store_gc_state_file.parent.mkdir(parents=True, exist_ok=True)
    paths.store_gc_state_file.write_text(
      json.dumps(state, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
  except OSError:
    return


def _default_store_pruner(paths: TriagePaths) -> bool:
  '''Garbage-collect the triage build store when free space runs low.

  Returns True only when a collection was run and succeeded; a full store is
  pure cache, so every valid path may be dropped.  A collection that leaves
  free space below the threshold again must not collect on every following
  session: until another ``STORE_GC_RETRIGGER_BYTES`` has been consumed, the
  store has barely regrown and collecting it only discards the dependency
  cache the next session builds from.
  '''
  free = _free_bytes(paths.store)
  if free >= STORE_MIN_FREE_BYTES:
    return False
  baseline = _store_gc_baseline(paths)
  if baseline is not None and free > baseline - STORE_GC_RETRIGGER_BYTES:
    return False
  sods = paths.venv / 'bin' / 'sods'
  if not sods.is_file() or not paths.store.is_dir():
    return False
  command = [
    str(sods),
    'store',
    '--store-dir',
    str(paths.store),
    '--db',
    str(paths.db),
    'gc',
    '--all',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      text=True,
      check=False,
      timeout=STORE_PRUNE_TIMEOUT_SECONDS,
    )
  except (OSError, subprocess.TimeoutExpired):
    return False
  if completed.returncode != 0:
    return False
  _record_store_gc_baseline(paths)
  return True


def _workspace_newest_mtime(path: Path) -> float:
  '''Return the newest mtime of ``path`` and the entries directly below it.

  A running build writes into the workspace root and its ``tmp``
  subdirectory, which updates those directory mtimes even though files
  deeper inside never bubble up to the root.
  '''
  try:
    newest = path.stat().st_mtime
  except OSError:
    return 0.0
  try:
    children = list(path.iterdir())
  except OSError:
    return newest
  for child in children:
    try:
      newest = max(newest, child.lstat().st_mtime)
    except OSError:
      continue
  return newest


def _remove_tree(path: Path) -> bool:
  '''Remove ``path`` even when the tree contains read-only directories.

  Unpacked dependency trees (for example a Go module cache) keep their
  directories read-only, which makes a plain ``rmtree`` fail and leave the
  workspace behind again.
  '''
  shutil.rmtree(path, ignore_errors=True)
  if not path.exists():
    return True
  for root, dirs, files in os.walk(path):
    for item in (root, *(os.path.join(root, name) for name in (*dirs, *files))):
      try:
        os.chmod(item, 0o700 if os.path.isdir(item) else 0o600)
      except OSError:
        continue
  shutil.rmtree(path, ignore_errors=True)
  return not path.exists()


def _stale_tree(path: Path, cutoff: float) -> bool:
  '''Return True when ``path`` is a real directory untouched since ``cutoff``.'''
  if path.is_symlink() or not path.is_dir():
    return False
  return _workspace_newest_mtime(path) < cutoff


def _remove_stale_build_dirs(
  temp_root: Path,
  *,
  max_age_seconds: float = STALE_BUILD_DIR_AGE_SECONDS,
  now: float | None = None,
) -> list[str]:
  '''Remove abandoned build workspaces and test temp trees; return their names.'''
  if not temp_root.is_dir():
    return []
  cutoff = (time.time() if now is None else now) - max_age_seconds
  removed: list[str] = []
  candidates = sorted(temp_root.glob(f'{BUILD_DIR_PREFIX}*')) + sorted(
    temp_root.glob(f'{ORIGIN_DIR_PREFIX}*')
  )
  for path in candidates:
    if not _stale_tree(path, cutoff):
      continue
    if _remove_tree(path):
      removed.append(path.name)
  for pytest_root in sorted(temp_root.glob(f'{PYTEST_TEMP_PREFIX}*')):
    if pytest_root.is_symlink() or not pytest_root.is_dir():
      continue
    # The live ``pytest-N`` bases are pytest's own rotation; only the
    # ``garbage-*`` bases abandoned by killed runs are collected here.
    for garbage in sorted(pytest_root.glob(f'{PYTEST_GARBAGE_PREFIX}*')):
      if not _stale_tree(garbage, cutoff):
        continue
      if _remove_tree(garbage):
        removed.append(f'{pytest_root.name}/{garbage.name}')
  return removed


def _remove_stale_output_staging(
  store_dir: Path,
  *,
  max_age_seconds: float = STALE_BUILD_DIR_AGE_SECONDS,
  now: float | None = None,
) -> list[str]:
  '''Remove output staging trees a killed build left in the store.

  Returns their names.  Only unregistered staging directories are candidates:
  every other store entry is owned by the store database and its garbage
  collection, so the sweep is limited to the engine's own staging prefix and
  the same age threshold protects a live build.
  '''
  if not store_dir.is_dir():
    return []
  cutoff = (time.time() if now is None else now) - max_age_seconds
  removed: list[str] = []
  for path in sorted(store_dir.glob(f'{OUTPUT_STAGING_PREFIX}*')):
    if not _stale_tree(path, cutoff):
      continue
    if _remove_tree(path):
      removed.append(path.name)
  return removed


def _default_build_dir_cleaner() -> list[str]:
  return _remove_stale_build_dirs(Path(tempfile.gettempdir()))


def _preserved_key(attr: str) -> str:
  return re.sub(r'[^A-Za-z0-9._-]', '_', attr) or 'unknown'


def _preserved_attr_dir(paths: TriagePaths, attr: str) -> Path:
  return paths.preserved_dir / _preserved_key(attr)


def _prune_stale_preserved_changes(paths: TriagePaths) -> list[str]:
  '''Drop preserved change sets whose attr can no longer be retried.

  A preserved patch only exists for the retry of the same attr.  When the
  queue entry disappears without a triage success (the importer worker
  converted the attr in a batch) or is reclassified to a terminal status, the
  patch is dead state: a terminal entry stays in the queue directory but is
  never selected again, so keeping its patch would restore an old diff if the
  attr were ever queued afresh.  Only an attr whose entry is still
  ``needs-triage`` keeps its preserved changes for the next attempt.
  '''
  if not paths.preserved_dir.is_dir():
    return []
  queued: set[str] = set()
  for path in sorted(paths.queue_dir.glob('*.json')):
    try:
      data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      continue
    if (
      isinstance(data, dict)
      and isinstance(data.get('attr'), str)
      and data.get('status') == 'needs-triage'
    ):
      queued.add(_preserved_key(data['attr']))
  removed: list[str] = []
  for directory in sorted(paths.preserved_dir.iterdir()):
    if directory.name in queued or not directory.is_dir():
      continue
    if _remove_tree(directory):
      removed.append(directory.name)
  return removed


def _repo_publishers(
  publisher_sods: GitPublisher,
  publisher_packages: GitPublisher,
) -> tuple[tuple[str, GitPublisher, str], ...]:
  return (
    ('sods.patch', publisher_sods, 'sods'),
    ('sods-packages.patch', publisher_packages, 'sods-packages'),
  )


def _restore_preserved_changes(
  paths: TriagePaths,
  entry: QueueEntry,
  publisher_sods: GitPublisher,
  publisher_packages: GitPublisher,
) -> list[str]:
  '''Re-apply the changes a previous failed session left behind.

  Without this the failure path resets both checkouts and the next attempt
  has to rediscover the same importer and package fixes.  Restoration happens
  before the importer retry so a restored systemic fix can convert the attr
  directly; a patch that no longer applies is dropped and the session starts
  from upstream main.
  '''
  directory = _preserved_attr_dir(paths, entry.attr)
  restored: list[str] = []
  for name, publisher, label in _repo_publishers(publisher_sods, publisher_packages):
    patch = directory / name
    if not patch.is_file():
      continue
    apply = getattr(publisher, 'apply_preserved', None)
    if apply is None:
      continue
    if apply(patch):
      restored.append(label)
    else:
      print(f'triage: dropped stale preserved patch {patch}')
  return restored


def _preserve_failed_changes(
  paths: TriagePaths,
  entry: QueueEntry,
  publisher_sods: GitPublisher,
  publisher_packages: GitPublisher,
) -> list[str]:
  '''Save a failed session's uncommitted changes for the next attempt.

  The previous preserved patch for this attr is removed first: the new patch
  is the session's complete remaining diff (restored changes included), so a
  repo that ended clean must not resurrect an older patch.
  '''
  directory = _preserved_attr_dir(paths, entry.attr)
  shutil.rmtree(directory, ignore_errors=True)
  preserved: list[str] = []
  for name, publisher, label in _repo_publishers(publisher_sods, publisher_packages):
    preserve = getattr(publisher, 'preserve_uncommitted', None)
    if preserve is None:
      continue
    if preserve(directory / name) is not None:
      preserved.append(label)
  return preserved


def _clear_preserved_changes(paths: TriagePaths, attr: str) -> None:
  shutil.rmtree(_preserved_attr_dir(paths, attr), ignore_errors=True)


def run_one(
  paths: TriagePaths,
  *,
  hermes_bin: str = 'hermes',
  max_attempts: int = 3,
  template: str,
  attr: str | None = None,
  timeout: int = SESSION_TIMEOUT_SECONDS,
  hermes_runner: Callable[[TriagePaths, str, int], int] | None = None,
  validator: Callable[[str], bool] | None = None,
  test_validator: Callable[[], bool] | None = None,
  import_retrier: Callable[[TriagePaths, str], str | None] | None = None,
  store_pruner: Callable[[TriagePaths], bool] | None = None,
  build_dir_cleaner: Callable[[], list[str]] | None = None,
  publisher_sods: GitPublisher | None = None,
  publisher_packages: GitPublisher | None = None,
) -> int:
  publisher_sods = publisher_sods or GitPublisher(paths.sods_repo)
  publisher_packages = publisher_packages or GitPublisher(paths.packages_repo)
  publisher_sods.sync()
  publisher_packages.sync()
  dropped = _prune_stale_preserved_changes(paths)
  if dropped:
    print(
      f'triage: removed {len(dropped)} stale preserved change sets '
      f'({", ".join(dropped)})'
    )
  entry = select_next_entry(paths.queue_dir, max_attempts=max_attempts)
  if attr is not None:
    selected = [
      item
      for item in (
        QueueEntry(
          path=p,
          attr=json.loads(p.read_text(encoding='utf-8')).get('attr', ''),
          data=json.loads(p.read_text(encoding='utf-8')),
        )
        for p in sorted(paths.queue_dir.glob('*.json'))
        if p.is_file()
      )
      if item.attr == attr
    ]
    entry = selected[0] if selected else None
  if entry is None:
    print('triage: no pending queue entry')
    return 0
  print(f'triage: target {entry.attr} ({entry.path})')
  restored = _restore_preserved_changes(
    paths, entry, publisher_sods, publisher_packages
  )
  if restored:
    print(
      f'triage: restored preserved changes for {entry.attr} ' f'({", ".join(restored)})'
    )
  # Reclaim abandoned build workspaces before measuring free space: removing
  # them can raise free space above the store's collection threshold and save
  # the whole dependency cache from being rebuilt.
  stale = list((build_dir_cleaner or _default_build_dir_cleaner)())
  stale.extend(_remove_stale_output_staging(paths.store))
  if stale:
    print(
      f'triage: removed {len(stale)} stale build leftovers '
      f'({_free_bytes(paths.store)} bytes free)'
    )
  if (store_pruner or _default_store_pruner)(paths):
    print(
      f'triage: garbage-collected build store ({_free_bytes(paths.store)} bytes free)'
    )
  validate = validator or (lambda name: _default_validator(paths, name))
  run_tests = test_validator or (lambda: _default_test_validator(paths))
  original_queue = (
    entry.path.read_text(encoding='utf-8') if entry.path.is_file() else None
  )
  original_entry = dict(entry.data)
  retried: str | None = None
  if _import_retry_can_help(entry.data):
    retried = (import_retrier or _default_import_retrier)(paths, entry.attr)
    print(f'triage: importer retry {entry.attr}: {retried or "no conversion"}')
  else:
    print(f'triage: importer retry skipped for {entry.attr} (dependency graph limit)')
  if retried is not None:
    if validate(retried) and run_tests():
      if entry.path.is_file():
        entry.path.unlink()
      _clear_preserved_changes(paths, entry.attr)
      publisher_sods.publish(f'nix-triage: support {entry.attr}')
      publisher_packages.publish(f'nix-triage: buildable {entry.attr} ({retried})')
      print(f'triage: success {entry.attr} -> {retried} (importer retry)')
      return 0
    if original_queue is not None:
      # The importer now converts the attr but the package does not build yet;
      # keep the queue entry so triage and failure accounting still see it.
      entry.data = _entry_after_import_retry(
        original_entry, retried_package=retried, refreshed=None
      )
      entry.path.write_text(_queue_entry_text(entry.data), encoding='utf-8')
  elif original_queue is not None and entry.path.is_file():
    reclassified = _queue_reclassification(entry.path, original_queue)
    if reclassified is not None:
      # The importer now files this attr under a terminal status instead of
      # needs-triage; publish that entry and skip the Hermes session.
      publisher_packages.publish(
        f'nix-triage: reclassify {entry.attr} ({reclassified})'
      )
      print(f'triage: importer reclassified {entry.attr} as {reclassified}')
      return 0
    entry.data = _entry_after_import_retry(
      original_entry,
      retried_package=None,
      refreshed=_read_queue_entry(entry.path),
    )
    entry.path.write_text(_queue_entry_text(entry.data), encoding='utf-8')
  prompt_text = build_prompt(entry, paths.root, template)
  session_entry_data = dict(entry.data)
  if restored:
    # The session must know its working tree is not pristine main, otherwise it
    # may treat the restored diff as foreign or revert it.
    prompt_text = (
      f'Changes preserved from the previous failed attempt for {entry.attr} '
      f'were restored in: {", ".join(restored)}. Review them with `git status` '
      'and `git diff`, keep or fix what is useful, and revert what is wrong '
      'before continuing.\n\n' + prompt_text
    )
  paths.prompt_file.write_text(prompt_text, encoding='utf-8')
  if paths.outcome_file.exists():
    paths.outcome_file.unlink()
  _write_validation_detail(paths, '')
  runner = hermes_runner or _default_hermes_runner
  hermes_status = runner(paths, hermes_bin, timeout)
  outcome = _read_outcome(paths.outcome_file)
  package = outcome.get('package') if isinstance(outcome, dict) else None
  claimed_build = (
    isinstance(outcome, dict)
    and outcome.get('status') == 'built'
    and isinstance(package, str)
    and bool(package)
  )
  if claimed_build and hermes_status != 0:
    # A session that hits its turn or time budget after the package built (for
    # example while writing its summary) still leaves a truthful outcome.json
    # and the built tree behind.  Validate that result instead of throwing the
    # build away and spending an attempt: validate() rebuilds the package from
    # the working tree and run_tests() runs the offline suite, so an outcome
    # written before the build really worked fails here anyway.
    print(
      f'triage: hermes exited {hermes_status} after declaring {package} built; '
      'validating the result'
    )
  build_validated = claimed_build and isinstance(package, str) and validate(package)
  build_ok = build_validated and run_tests()
  if build_ok:
    assert package is not None
    if _record_target_alias(paths.packages_repo, entry.attr, package):
      print(f'triage: recorded {entry.attr} as an alias of {package}')
    if entry.path.is_file():
      entry.path.unlink()
    _clear_preserved_changes(paths, entry.attr)
    publisher_sods.publish(f'nix-triage: support {entry.attr}')
    publisher_packages.publish(f'nix-triage: buildable {entry.attr} ({package})')
    print(f'triage: success {entry.attr} -> {package}')
    return 0
  outcome_status = outcome.get('status') if isinstance(outcome, dict) else None
  outcome_error = outcome.get('error') if isinstance(outcome, dict) else None
  # A session that crashed, timed out or exited without writing outcome.json
  # left no verdict: it did not conclude the package is unbuildable, so the
  # entry must not spend its last attempt and retire as needs-human.
  no_verdict = outcome_status is None
  error = (
    outcome_error
    if isinstance(outcome_error, str)
    else (
      f'hermes failed or timed out without an outcome (exit {hermes_status})'
      if no_verdict
      else (
        _claimed_build_failure(paths, str(package), build_validated)
        if claimed_build
        else f'hermes failed (exit {hermes_status}) or build validation failed'
      )
    )
  )
  terminal_status = (
    outcome_status
    if isinstance(outcome_status, str) and outcome_status in _TERMINAL_IMPORT_STATUSES
    else None
  )
  # Both checkouts are about to be reset to upstream main; save the session's
  # uncommitted fixes first so the retry starts from them.
  preserved = _preserve_failed_changes(paths, entry, publisher_sods, publisher_packages)
  if preserved:
    print(
      f'triage: preserved uncommitted changes for {entry.attr} '
      f'({", ".join(preserved)})'
    )
  publisher_sods.sync()
  publisher_packages.sync()
  fresh = select_next_entry(paths.queue_dir, max_attempts=max_attempts)
  target = fresh if fresh is not None and fresh.attr == entry.attr else None
  if target is None:
    path_for_entry = paths.queue_dir / entry.path.name
    try:
      data = json.loads(path_for_entry.read_text(encoding='utf-8'))
      if isinstance(data, dict) and data.get('attr') == entry.attr:
        target = QueueEntry(path=path_for_entry, attr=entry.attr, data=data)
    except (OSError, ValueError):
      target = None
  if target is not None:
    merged_data = _restore_refreshed_entry_fields(
      target.data, original_entry, session_entry_data
    )
    if merged_data != target.data:
      target = QueueEntry(path=target.path, attr=target.attr, data=merged_data)
  if terminal_status is not None:
    # The session confirmed an importer terminal classification (for example
    # a Nix setup hook with ``not-a-package``): record that exact status so
    # the entry leaves the triage loop instead of being retried for the same
    # conclusion.
    if target is not None:
      record_failure(target, error, max_attempts, status=terminal_status)
      publisher_packages.publish(
        f'nix-triage: reclassify {entry.attr} ({terminal_status})'
      )
    print(f'triage: reclassified {entry.attr} as {terminal_status}: {error}')
    return 0
  # Only a ``needs-human`` outcome retires the entry: it states the package
  # cannot be built (source-less recipe, unsupported build system, graph above
  # the importer limit).  An ``incomplete`` outcome (a slow dependency chain
  # exhausted the session budget while the package still looked buildable)
  # never spends the last attempt, so a later session resumes it with the
  # preserved changes and warm build store instead of retiring a buildable
  # package.  A session that left no outcome at all (crash, timeout, killed at
  # budget) is the same situation and is treated the same way.  Other failures
  # spend one attempt.
  needs_human = outcome_status == 'needs-human'
  incomplete = outcome_status == 'incomplete' or no_verdict
  if target is not None:
    record_failure(
      target, error, max_attempts, terminal=needs_human, incomplete=incomplete
    )
    publisher_packages.publish(
      f'nix-triage: needs-human {entry.attr}'
      if needs_human
      else f'nix-triage: record failed attempt for {entry.attr}'
    )
  print(f'triage: failed {entry.attr}: {error}')
  return 0


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--triage-root', default=str(DEFAULT_TRIAGE_ROOT))
  parser.add_argument('--hermes-bin', default='hermes')
  parser.add_argument('--max-attempts', type=int, default=3)
  parser.add_argument('--attr', default=None)
  parser.add_argument('--dry-run', action='store_true')
  subparsers = parser.add_subparsers(dest='command')
  subparsers.add_parser('list')
  subparsers.add_parser('run-one')
  arguments = parser.parse_args(argv)
  paths = TriagePaths.for_root(Path(arguments.triage_root).resolve())
  if arguments.command == 'list':
    entry = select_next_entry(paths.queue_dir, max_attempts=arguments.max_attempts)
    if entry is None:
      print('triage: no pending queue entry')
    else:
      print(f'{entry.attr}\t{entry.path}')
    return 0
  template = DEFAULT_TEMPLATE.read_text(encoding='utf-8')
  if arguments.dry_run:
    publisher = GitPublisher(paths.packages_repo)
    publisher.sync()
    entry = select_next_entry(paths.queue_dir, max_attempts=arguments.max_attempts)
    if entry is None:
      print('triage: no pending queue entry')
      return 0
    print(build_prompt(entry, paths.root, template))
    return 0
  try:
    return run_one(
      paths,
      hermes_bin=arguments.hermes_bin,
      max_attempts=arguments.max_attempts,
      template=template,
      attr=arguments.attr,
    )
  except (OSError, RuntimeError, ValueError) as error:
    print(f'triage: {error}', file=sys.stderr)
    return 1


if __name__ == '__main__':
  raise SystemExit(main())
