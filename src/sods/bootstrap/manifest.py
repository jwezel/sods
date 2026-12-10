'''Bootstrap seed manifests, writing, and verification.'''

from __future__ import annotations

import json
from pathlib import Path

from sods.bootstrap.errors import BootstrapError
from sods.bootstrap.hex0 import assemble_hex0
from sods.bootstrap.hex1 import assemble_hex1
from sods.bootstrap.hex2 import assemble_hex2
from sods.bootstrap.hex3 import assemble_hex3
from sods.bootstrap.hex4 import assemble_hex4
from sods.bootstrap.hex5 import assemble_hex5
from sods.bootstrap.hex6 import assemble_hex6
from sods.bootstrap.hex7 import assemble_hex7
from sods.bootstrap.hex8 import assemble_hex8
from sods.bootstrap.hex10 import assemble_hex10
from sods.bootstrap.hex11 import assemble_hex11
from sods.bootstrap.hex9 import assemble_hex9
from sods.core.hashing import Hash, sha256
from sods.core.values import record


@record
class BootstrapArtifact:
  '''One stage0 source file and the hash of the binary it assembles to.'''

  name: str
  architecture: str
  source_file: str
  sha256: Hash
  description: str = ''
  source: str = ''
  format: str = 'hex0'


@record
class BootstrapSeed:
  '''The versioned set of stage0 artifacts.'''

  version: int
  artifacts: tuple[BootstrapArtifact, ...] = ()

  def to_json(self) -> str:
    '''Return the deterministic seed manifest.'''
    payload = {
      'version': self.version,
      'artifacts': [
        {
          'name': artifact.name,
          'architecture': artifact.architecture,
          'source_file': artifact.source_file,
          'sha256': artifact.sha256.hexdigest,
          'description': artifact.description,
          'format': artifact.format,
        }
        for artifact in self.artifacts
      ],
    }
    return json.dumps(payload, indent=2, sort_keys=True) + '\n'


def _safe_child(directory: Path, name: str) -> Path:
  if not name or Path(name).name != name or name in {'.', '..'}:
    raise BootstrapError(f'invalid seed file name: {name!r}')
  root = directory.resolve()
  candidate = (directory / name).resolve()
  if candidate != root and not candidate.is_relative_to(root):
    raise BootstrapError(f'seed file escapes its directory: {name!r}')
  return candidate


def load_seed(directory: Path) -> BootstrapSeed:
  '''Read ``seed.json`` and its source files.'''
  directory = Path(directory)
  try:
    data = json.loads((directory / 'seed.json').read_text(encoding='utf-8'))
  except (OSError, ValueError) as error:
    raise BootstrapError(f'cannot read seed manifest: {error}') from error
  if (
    not isinstance(data, dict)
    or data.get('version') != 1
    or not isinstance(data.get('artifacts'), list)
  ):
    raise BootstrapError('unsupported seed manifest')
  artifacts: list[BootstrapArtifact] = []
  for item in data['artifacts']:
    if not isinstance(item, dict):
      raise BootstrapError('invalid seed artifact')
    name = item.get('name')
    architecture = item.get('architecture')
    source_file = item.get('source_file')
    digest = item.get('sha256')
    if not all(
      isinstance(value, str) for value in (name, architecture, source_file, digest)
    ):
      raise BootstrapError(
        'seed artifact is missing name, architecture, source, or hash'
      )
    try:
      hashed = Hash.from_hex(str(digest))
    except ValueError as error:
      raise BootstrapError(f'{name}: invalid sha256: {error}') from error
    format_name = item.get('format', 'hex0')
    if format_name not in {
      'hex0',
      'hex1',
      'hex2',
      'hex3',
      'hex4',
      'hex5',
      'hex6',
      'hex7',
      'hex8',
      'hex9',
      'hex10',
      'hex11',
    }:
      raise BootstrapError(f'{name}: unsupported assembler format {format_name!r}')
    source_path = _safe_child(directory, str(source_file))
    try:
      source = source_path.read_text(encoding='utf-8')
    except OSError as error:
      raise BootstrapError(f'{name}: cannot read {source_path}: {error}') from error
    artifacts.append(
      BootstrapArtifact(
        name=str(name),
        architecture=str(architecture),
        source_file=str(source_file),
        sha256=hashed,
        description=str(item.get('description', '')),
        source=source,
        format=str(format_name),
      )
    )
  return BootstrapSeed(1, tuple(artifacts))


def assemble_artifact(artifact: BootstrapArtifact) -> bytes:
  '''Assemble one artifact with its declared language.'''
  if artifact.format == 'hex0':
    return assemble_hex0(artifact.source)
  if artifact.format == 'hex1':
    return assemble_hex1(artifact.source)
  if artifact.format == 'hex2':
    return assemble_hex2(artifact.source)
  if artifact.format == 'hex3':
    return assemble_hex3(artifact.source)
  if artifact.format == 'hex4':
    return assemble_hex4(artifact.source)
  if artifact.format == 'hex5':
    return assemble_hex5(artifact.source)
  if artifact.format == 'hex6':
    return assemble_hex6(artifact.source)
  if artifact.format == 'hex7':
    return assemble_hex7(artifact.source)
  if artifact.format == 'hex8':
    return assemble_hex8(artifact.source)
  if artifact.format == 'hex9':
    return assemble_hex9(artifact.source)
  if artifact.format == 'hex10':
    return assemble_hex10(artifact.source)
  if artifact.format == 'hex11':
    return assemble_hex11(artifact.source)
  raise BootstrapError(
    f'{artifact.name}: unsupported assembler format {artifact.format!r}'
  )


def write_seed(directory: Path, seed: BootstrapSeed) -> tuple[Path, ...]:
  '''Write the manifest, sources, and assembled stage0 binaries.'''
  directory = Path(directory)
  directory.mkdir(parents=True, exist_ok=True)
  manifest_path = directory / 'seed.json'
  if manifest_path.exists():
    raise BootstrapError(f'refusing to overwrite {manifest_path}')
  written: list[Path] = [manifest_path]
  manifest_path.write_text(seed.to_json(), encoding='utf-8')
  for artifact in seed.artifacts:
    source_path = _safe_child(directory, artifact.source_file)
    binary_path = _safe_child(directory, artifact.name)
    source_path.write_text(artifact.source, encoding='utf-8')
    binary = assemble_artifact(artifact)
    if sha256(binary) != artifact.sha256:
      raise BootstrapError(f'{artifact.name}: source does not match the seed hash')
    binary_path.write_bytes(binary)
    binary_path.chmod(0o755)
    written.extend((source_path, binary_path))
  return tuple(written)


def verify_seed(directory: Path) -> tuple[BootstrapArtifact, ...]:
  '''Assemble every source and verify its declared hash and binary.'''
  directory = Path(directory)
  seed = load_seed(directory)
  for artifact in seed.artifacts:
    assembled = assemble_artifact(artifact)
    if sha256(assembled) != artifact.sha256:
      raise BootstrapError(f'{artifact.name}: assembled source hash mismatch')
    binary_path = _safe_child(directory, artifact.name)
    try:
      binary = binary_path.read_bytes()
    except OSError as error:
      raise BootstrapError(
        f'{artifact.name}: cannot read {binary_path}: {error}'
      ) from error
    if sha256(binary) != artifact.sha256:
      raise BootstrapError(f'{artifact.name}: binary hash mismatch')
  return seed.artifacts
