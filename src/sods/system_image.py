'''Assemble a minimal bootable image from a rootfs tree and a kernel.'''

from __future__ import annotations

import gzip
import os
import shutil
import stat
import subprocess
from collections.abc import Iterable
from pathlib import Path

from sods.core.errors import SodsError
from sods.core.values import record

_COPIED_BINARIES = ('bash', 'sh', 'cat', 'sleep', 'uname', 'ls')
_INIT = '''#!/bin/sh
echo "SODS_BOOT_OK"
started=0
if [ -f /etc/sods/services ]; then
  while IFS='|' read -r enabled name third fourth; do
    case "$enabled" in
      1|true|yes) ;;
      *) continue ;;
    esac
    if [ -n "$fourth" ]; then
      restart=$third
      command=$fourth
    else
      restart=0
      command=$third
    fi
    [ -n "$command" ] || continue
    case "$restart" in
      1|true|yes)
        ( while :; do /bin/sh -c "$command"; sleep 1; done ) &
        ;;
      *)
        /bin/sh -c "$command" &
        ;;
    esac
    echo "SODS_SERVICE_STARTED $name"
    started=$((started + 1))
  done < /etc/sods/services
fi
if [ "$started" -gt 0 ]; then
  echo "SODS_SERVICES_OK"
  while :; do
    wait
    sleep 1
  done
fi
echo "SODS_NO_SERVICES"
exec /bin/sh
'''


class ImageError(SodsError):
  '''A boot image could not be assembled.'''


@record
class ImageResult:
  '''Paths written by the image builder.'''

  output: str
  rootfs: str
  initrd: str
  kernel: str
  iso: str | None = None


def _newc_entry(
  name: bytes, mode: int, data: bytes, inode: int, nlink: int = 1
) -> bytes:
  fields = (
    inode,
    mode,
    0,
    0,
    nlink,
    0,
    len(data),
    0,
    0,
    0,
    0,
    len(name) + 1,
    0,
  )
  header = b'070701' + b''.join(f'{value:08x}'.encode() for value in fields)
  prefix = header + name + b'\0'
  prefix += b'\0' * (-len(prefix) % 4)
  payload = prefix + data
  return payload + b'\0' * (-len(data) % 4)


def _cpio_entries(root: Path) -> bytes:
  chunks: list[bytes] = []
  inode = 1
  chunks.append(_newc_entry(b'.', stat.S_IFDIR | 0o755, b'', inode, 2))
  inode += 1
  for path in sorted(root.rglob('*'), key=lambda item: item.as_posix()):
    relative = path.relative_to(root)
    name = relative.as_posix().encode('utf-8')
    info = os.lstat(path)
    if stat.S_ISDIR(info.st_mode):
      mode = stat.S_IFDIR | (stat.S_IMODE(info.st_mode) or 0o755)
      chunks.append(_newc_entry(name, mode, b'', inode, 2))
    elif stat.S_ISLNK(info.st_mode):
      mode = stat.S_IFLNK | 0o777
      chunks.append(_newc_entry(name, mode, os.readlink(path).encode('utf-8'), inode))
    elif stat.S_ISREG(info.st_mode):
      mode = stat.S_IFREG | (stat.S_IMODE(info.st_mode) or 0o644)
      chunks.append(_newc_entry(name, mode, path.read_bytes(), inode))
    else:
      raise ImageError(f'unsupported rootfs entry: {relative}')
    inode += 1
  chunks.append(_newc_entry(b'TRAILER!!!', 0, b'', 0))
  return b''.join(chunks)


def _is_elf(path: Path) -> bool:
  try:
    with path.open('rb') as handle:
      return handle.read(4) == b'\x7fELF'
  except OSError:
    return False


def _shared_libraries(binary: Path) -> dict[str, Path]:
  '''Return the destination-relative library name -> host path for ``binary``.'''
  completed = subprocess.run(
    ['ldd', str(binary)], capture_output=True, text=True, check=False
  )
  if completed.returncode != 0:
    return {}
  libraries: dict[str, Path] = {}
  for raw in completed.stdout.splitlines():
    line = raw.strip()
    if '=>' in line:
      left, rest = line.split('=>', 1)
      left = left.strip()
      target = rest.split(' (', 1)[0].strip()
      if target == 'not found':
        raise ImageError(f'{binary} needs a library that is not installed: {left}')
      if left.startswith('/'):
        # An explicit interpreter: the kernel uses this path, so keep that file
        # rather than the host loader ldd resolved for its own use.
        libraries[left.lstrip('/')] = Path(left)
      elif target.startswith('/'):
        libraries[f'usr/lib/{left}'] = Path(target)
    elif line.startswith('/') and ' (' in line:
      target = line.split(' (', 1)[0].strip()
      libraries[target.lstrip('/')] = Path(target)
  return libraries


def _copy_entry(source: Path, destination: Path) -> None:
  destination.parent.mkdir(parents=True, exist_ok=True)
  if source.is_symlink():
    if destination.exists() or destination.is_symlink():
      destination.unlink()
    destination.symlink_to(os.readlink(source))
    return
  shutil.copy2(source, destination)
  destination.chmod(stat.S_IMODE(source.stat().st_mode))


def _install_userland(package: Path, destination: Path) -> list[Path]:
  '''Copy ``bin``/``sbin`` from a package output and return the ELF files.'''
  if not package.is_dir():
    raise ImageError(f'userland package is not a directory: {package}')
  binaries: list[Path] = []
  for subdirectory in ('bin', 'sbin'):
    source = package / subdirectory
    if not source.is_dir():
      continue
    for entry in sorted(source.iterdir()):
      if not (entry.is_file() or entry.is_symlink()):
        continue
      target = destination / subdirectory / entry.name
      _copy_entry(entry, target)
      resolved = target.resolve()
      if resolved.is_file() and _is_elf(resolved):
        binaries.append(target)
  terminfo = package / 'share/terminfo'
  if terminfo.is_dir():
    shutil.copytree(terminfo, destination / 'share/terminfo', dirs_exist_ok=True)
  return binaries


def _install_libraries(binaries: Iterable[Path], destination: Path) -> None:
  libraries: dict[str, Path] = {}
  for binary in binaries:
    libraries.update(_shared_libraries(binary.resolve()))
  for name, source in sorted(libraries.items()):
    names = [name]
    if name.startswith('usr/lib/'):
      # The bootstrap glibc's loader searches /usr/lib64 by default; the
      # host glibc searches /usr/lib.  Install both so either loader works.
      names.append('usr/lib64/' + name[len('usr/lib/') :])
    for target_name in names:
      target = destination / target_name
      target.parent.mkdir(parents=True, exist_ok=True)
      resolved = source.resolve()
      shutil.copy2(resolved, target)
      target.chmod(stat.S_IMODE(resolved.stat().st_mode))


def _assemble_rootfs(
  source: Path,
  destination: Path,
  init: Path | None = None,
  userland: Iterable[Path] = (),
) -> None:
  if not source.is_dir():
    raise ImageError(f'rootfs source is not a directory: {source}')
  destination.mkdir(parents=True)
  for directory in ('bin', 'dev', 'etc', 'mnt', 'proc', 'sys', 'tmp'):
    (destination / directory).mkdir(parents=True)
  for name in _COPIED_BINARIES:
    candidate = source / 'bin' / name
    if candidate.is_file():
      target = destination / 'bin' / name
      shutil.copy2(candidate, target)
      target.chmod(0o755)
  binaries: list[Path] = []
  for package in userland:
    binaries.extend(_install_userland(Path(package), destination))
  if binaries:
    _install_libraries(binaries, destination)
    lib = destination / 'lib'
    if (destination / 'usr/lib').is_dir() and not lib.exists() and not lib.is_symlink():
      lib.symlink_to('usr/lib')
  source_etc = source / 'etc'
  if source_etc.is_dir():
    shutil.copytree(source_etc, destination / 'etc', dirs_exist_ok=True)
  init_path = destination / 'init'
  if init is not None:
    shutil.copyfile(init, init_path)
  else:
    init_path.write_text(_INIT, encoding='utf-8')
  init_path.chmod(0o755)


def _grub_config() -> str:
  return (
    'set timeout=0\n'
    'set default=0\n'
    'menuentry "SODS" {\n'
    '  linux /boot/vmlinuz console=ttyS0 rdinit=/init panic=-1\n'
    '  initrd /boot/initrd.img\n'
    '}\n'
  )


def build_image(
  *,
  output: Path | str,
  kernel: Path | str,
  rootfs: Path | str,
  config: Path | str | None = None,
  init: Path | str | None = None,
  userland: Iterable[Path | str] = (),
  make_iso: bool = True,
) -> ImageResult:
  '''Build ``rootfs``, ``initrd.cpio.gz``, and optionally ``sods.iso``.

  ``config`` optionally names a `sods system build` tree; its ``etc``
  directory is merged over the assembled rootfs so the declarative hostname,
  locale, and service list reach the image.  ``userland`` names converted
  package outputs whose ``bin``/``sbin`` files are installed over the seeded
  rootfs, together with the shared-library closure those binaries need.
  '''
  output_path = Path(output)
  kernel_path = Path(kernel)
  rootfs_source = Path(rootfs)
  if not kernel_path.is_file():
    raise ImageError(f'kernel does not exist: {kernel_path}')
  output_path.mkdir(parents=True, exist_ok=True)
  destination = output_path / 'rootfs'
  if destination.exists():
    shutil.rmtree(destination)
  _assemble_rootfs(
    rootfs_source,
    destination,
    Path(init) if init is not None else None,
    tuple(Path(package) for package in userland),
  )
  if config is not None:
    config_root = Path(config)
    if not config_root.is_dir():
      raise ImageError(f'system config is not a directory: {config_root}')
    config_etc = config_root / 'etc'
    if config_etc.is_dir():
      shutil.copytree(config_etc, destination / 'etc', dirs_exist_ok=True)
  initrd = output_path / 'initrd.cpio.gz'
  initrd.write_bytes(gzip.compress(_cpio_entries(destination), mtime=0))
  iso: Path | None = None
  if make_iso:
    executable = shutil.which('grub-mkrescue')
    if executable is None:
      raise ImageError('grub-mkrescue is not installed')
    iso_root = output_path / 'iso'
    if iso_root.exists():
      shutil.rmtree(iso_root)
    (iso_root / 'boot' / 'grub').mkdir(parents=True)
    shutil.copyfile(kernel_path, iso_root / 'boot' / 'vmlinuz')
    shutil.copyfile(initrd, iso_root / 'boot' / 'initrd.img')
    (iso_root / 'boot' / 'grub' / 'grub.cfg').write_text(
      _grub_config(), encoding='utf-8'
    )
    iso = output_path / 'sods.iso'
    try:
      subprocess.run(
        [executable, '-o', str(iso), str(iso_root)],
        check=True,
        capture_output=True,
      )
    except subprocess.CalledProcessError as error:
      detail = error.stderr.decode('utf-8', 'replace').strip()
      raise ImageError(f'grub-mkrescue failed: {detail}') from error
  return ImageResult(
    output=str(output_path),
    rootfs=str(destination),
    initrd=str(initrd),
    kernel=str(kernel_path),
    iso=str(iso) if iso is not None else None,
  )
