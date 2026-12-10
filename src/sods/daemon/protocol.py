'''Daemon JSON payloads shared by server and client.'''

from __future__ import annotations

from pathlib import Path

from sods.core.hashing import Hash
from sods.core.storepath import StorePath
from sods.core.values import Map, record
from sods.engine.build import BuildResult
from sods.store.store import GcResult, PathInfo, VerifyIssue


@record
class NarExport:
  '''A path's NAR and metadata, sent as a header plus a binary body.'''

  info: PathInfo
  nar: bytes


def path_info_payload(info: PathInfo) -> dict[str, object]:
  '''Serialise a ``PathInfo``.'''
  return {
    'path': str(info.path),
    'nar_hash': str(info.nar_hash),
    'nar_size': info.nar_size,
    'deriver': str(info.deriver) if info.deriver is not None else None,
    'references': sorted(str(reference) for reference in info.references),
    'registration_time': info.registration_time,
    'ultimate': info.ultimate,
  }


def nar_export_payload(export: NarExport) -> dict[str, object]:
  '''Serialise the header for a NAR export; the NAR follows as raw bytes.'''
  payload = path_info_payload(export.info)
  payload['size'] = len(export.nar)
  return payload


def path_info_from_payload(payload: dict[str, object], store_dir: str) -> PathInfo:
  '''Deserialise a ``PathInfo``.'''
  deriver = payload.get('deriver')
  references = payload.get('references')
  if not isinstance(references, list):
    raise ValueError('invalid references payload')
  return PathInfo(
    path=StorePath.parse(str(payload['path']), store_dir),
    nar_hash=Hash.parse(str(payload['nar_hash'])),
    nar_size=int(str(payload['nar_size'])),
    deriver=StorePath.parse(str(deriver), store_dir) if deriver else None,
    references=frozenset(
      StorePath.parse(str(reference), store_dir) for reference in references
    ),
    registration_time=int(str(payload['registration_time'])),
    ultimate=bool(payload['ultimate']),
  )


def issues_payload(issues: tuple[VerifyIssue, ...]) -> list[dict[str, str]]:
  '''Serialise verification issues.'''
  return [{'path': str(issue.path), 'message': issue.message} for issue in issues]


def gc_result_payload(result: GcResult) -> dict[str, object]:
  '''Serialise a garbage-collection result.'''
  return {
    'removed': [str(path) for path in result.removed],
    'bytes_freed': result.bytes_freed,
  }


def build_result_payload(result: BuildResult) -> dict[str, object]:
  '''Serialise a build result.'''
  return {
    'drv': str(result.drv_path),
    'outputs': {name: str(path) for name, path in result.outputs.items()},
    'log': str(result.log_path) if result.log_path is not None else None,
    'built': result.built,
    'duration': result.duration,
  }


def build_result_from_payload(
  payload: dict[str, object], store_dir: str
) -> BuildResult:
  '''Deserialise a build result.'''
  outputs = payload.get('outputs')
  if not isinstance(outputs, dict):
    raise ValueError('invalid build outputs')
  log = payload.get('log')
  return BuildResult(
    drv_path=StorePath.parse(str(payload['drv']), store_dir),
    outputs=Map(
      (str(name), StorePath.parse(str(path), store_dir))
      for name, path in outputs.items()
    ),
    log_path=Path(str(log)) if log else None,
    built=bool(payload['built']),
    duration=float(str(payload['duration'])),
  )
