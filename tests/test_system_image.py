'''Structural tests for the boot-image assembly.'''

from __future__ import annotations

import gzip
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.system_image import build_image


def _rootfs(tmp_path: Path) -> Path:
  root = tmp_path / 'rootfs'
  (root / 'bin').mkdir(parents=True)
  (root / 'bin' / 'sh').write_text('#!/bin/sh\nexit 0\n')
  (root / 'bin' / 'cat').write_text('#!/bin/sh\nexit 0\n')
  (root / 'bin' / 'sh').chmod(0o755)
  (root / 'bin' / 'cat').chmod(0o755)
  return root


def _kernel(tmp_path: Path) -> Path:
  kernel = tmp_path / 'vmlinuz'
  kernel.write_bytes(b'not a real kernel')
  return kernel


def _cpio_names(data: bytes) -> dict[str, tuple[int, bytes]]:
  entries: dict[str, tuple[int, bytes]] = {}
  position = 0
  while position + 110 <= len(data):
    header = data[position : position + 110]
    if header[:6] != b'070701':
      break
    mode = int(header[14:22], 16)
    size = int(header[54:62], 16)
    name_size = int(header[94:102], 16)
    name_start = position + 110
    name = data[name_start : name_start + name_size - 1].decode('utf-8')
    data_start = name_start + name_size
    data_start += -data_start % 4
    payload = data[data_start : data_start + size]
    if name == 'TRAILER!!!':
      break
    entries[name] = (mode, payload)
    position = data_start + size
    position += -position % 4
  return entries


def test_builds_rootfs_and_initrd(tmp_path: Path) -> None:
  result = build_image(
    output=tmp_path / 'image',
    kernel=_kernel(tmp_path),
    rootfs=_rootfs(tmp_path),
    make_iso=False,
  )
  initrd = Path(result.initrd)
  assert initrd.is_file()
  entries = _cpio_names(gzip.decompress(initrd.read_bytes()))
  assert 'init' in entries
  assert 'bin/sh' in entries
  assert entries['init'][0] & 0o111
  assert entries['init'][1].startswith(b'#!/bin/sh')
  assert b'SODS_SERVICE_STARTED' in entries['init'][1]
  assert b'SODS_SERVICES_OK' in entries['init'][1]


def test_image_carries_the_service_file(tmp_path: Path) -> None:
  rootfs = _rootfs(tmp_path)
  (rootfs / 'etc/sods').mkdir(parents=True)
  (rootfs / 'etc/sods/services').write_text(
    '1|greet|/bin/echo hello\n', encoding='utf-8'
  )
  result = build_image(
    output=tmp_path / 'image',
    kernel=_kernel(tmp_path),
    rootfs=rootfs,
    make_iso=False,
  )
  entries = _cpio_names(gzip.decompress(Path(result.initrd).read_bytes()))
  assert entries['etc/sods/services'][1] == b'1|greet|/bin/echo hello\n'


def test_image_merges_a_system_config(tmp_path: Path) -> None:
  config = tmp_path / 'config'
  (config / 'etc/sods').mkdir(parents=True)
  (config / 'etc/sods/services').write_text('1|greet|echo hello\n', encoding='utf-8')
  (config / 'etc/hostname').write_text('demo\n', encoding='utf-8')
  result = build_image(
    output=tmp_path / 'image',
    kernel=_kernel(tmp_path),
    rootfs=_rootfs(tmp_path),
    config=config,
    make_iso=False,
  )
  entries = _cpio_names(gzip.decompress(Path(result.initrd).read_bytes()))
  assert entries['etc/sods/services'][1] == b'1|greet|echo hello\n'
  assert entries['etc/hostname'][1] == b'demo\n'


def test_cli_builds_an_image_from_an_os_config(tmp_path: Path) -> None:
  config = tmp_path / 'system.py'
  config.write_text(
    'from sods.core.text import Text\n'
    'from sods.system import OperatingSystem, Service\n'
    '\n'
    'OS = OperatingSystem(\n'
    "    hostname='image-demo',\n"
    "    services=(Service('greet', Text('echo hi')),),\n"
    ')\n',
    encoding='utf-8',
  )
  output = tmp_path / 'out'
  assert (
    main(
      [
        'system',
        'image',
        '--kernel',
        str(_kernel(tmp_path)),
        '--rootfs',
        str(_rootfs(tmp_path)),
        '--output',
        str(output),
        '--os',
        str(config),
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
        '--state-dir',
        str(tmp_path / 'state'),
        '--no-iso',
      ]
    )
    == 0
  )
  assert (output / 'rootfs' / 'etc/hostname').read_text().strip() == 'image-demo'
  assert (output / 'rootfs' / 'etc/sods/services').read_text().strip() == (
    '1|greet|0|echo hi'
  )


def test_image_installs_a_userland_closure(tmp_path: Path) -> None:
  executable = shutil.which('true')
  if executable is None:
    pytest.skip('a host true binary is required')
  if Path(executable).read_bytes()[:4] != b'\x7fELF':
    pytest.skip('the host true binary is not an ELF file')
  package = tmp_path / 'userland-package'
  (package / 'bin').mkdir(parents=True)
  shutil.copy2(executable, package / 'bin' / 'sh')
  (package / 'bin' / 'sh').chmod(0o755)
  result = build_image(
    output=tmp_path / 'image',
    kernel=_kernel(tmp_path),
    rootfs=_rootfs(tmp_path),
    userland=[package],
    make_iso=False,
  )
  entries = _cpio_names(gzip.decompress(Path(result.initrd).read_bytes()))
  assert entries['bin/sh'][1][:4] == b'\x7fELF'
  assert any(name.startswith('usr/lib/') and 'libc.so' in name for name in entries)
  assert any('ld-linux' in name for name in entries)


def test_cli_accepts_a_userland_package(tmp_path: Path) -> None:
  executable = shutil.which('true')
  if executable is None:
    pytest.skip('a host true binary is required')
  package = tmp_path / 'userland-package'
  (package / 'bin').mkdir(parents=True)
  shutil.copy2(executable, package / 'bin' / 'sh')
  output = tmp_path / 'out'
  assert (
    main(
      [
        'system',
        'image',
        '--kernel',
        str(_kernel(tmp_path)),
        '--rootfs',
        str(_rootfs(tmp_path)),
        '--output',
        str(output),
        '--userland',
        str(package),
        '--no-iso',
      ]
    )
    == 0
  )
  assert (output / 'rootfs' / 'bin' / 'sh').read_bytes()[:4] == b'\x7fELF'
  assert (output / 'rootfs' / 'usr' / 'lib').is_dir()
  assert (output / 'rootfs' / 'lib').is_symlink()


def test_image_uses_a_custom_init(tmp_path: Path) -> None:
  custom = tmp_path / 'custom-init'
  custom.write_bytes(b'#!/bin/sh\necho custom init\n')
  custom.chmod(0o755)
  result = build_image(
    output=tmp_path / 'image',
    kernel=_kernel(tmp_path),
    rootfs=_rootfs(tmp_path),
    init=custom,
    make_iso=False,
  )
  entries = _cpio_names(gzip.decompress(Path(result.initrd).read_bytes()))
  assert entries['init'][1] == custom.read_bytes()


def test_cli_builds_the_image_without_iso(tmp_path: Path) -> None:
  output = tmp_path / 'out'
  config = tmp_path / 'config'
  (config / 'etc/sods').mkdir(parents=True)
  (config / 'etc/sods/services').write_text('1|greet|echo hi\n')
  assert (
    main(
      [
        'system',
        'image',
        '--kernel',
        str(_kernel(tmp_path)),
        '--rootfs',
        str(_rootfs(tmp_path)),
        '--output',
        str(output),
        '--config',
        str(config),
        '--no-iso',
      ]
    )
    == 0
  )
  assert (output / 'initrd.cpio.gz').is_file()
  assert (output / 'rootfs' / 'init').is_file()
  assert (output / 'rootfs' / 'etc/sods/services').is_file()


@pytest.mark.skipif(
  shutil.which('grub-mkrescue') is None, reason='grub-mkrescue is required'
)
def test_builds_a_bootable_iso(tmp_path: Path) -> None:
  result = build_image(
    output=tmp_path / 'image',
    kernel=_kernel(tmp_path),
    rootfs=_rootfs(tmp_path),
  )
  assert result.iso is not None
  iso = Path(result.iso)
  assert iso.is_file()
  data = iso.read_bytes()
  assert data[0x8001:0x8006] == b'CD001'


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None,
  reason='qemu-system-x86_64 is required',
)
def test_qemu_boots_the_initrd(tmp_path: Path) -> None:
  kernel = os.environ.get('SODS_TEST_KERNEL')
  rootfs = os.environ.get('SODS_TEST_ROOTFS')
  if not kernel or not rootfs:
    pytest.skip('set SODS_TEST_KERNEL and SODS_TEST_ROOTFS')
  result = build_image(
    output=tmp_path / 'image',
    kernel=kernel,
    rootfs=rootfs,
    make_iso=False,
  )
  command = [
    'qemu-system-x86_64',
    '-m',
    '256M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-kernel',
    result.kernel,
    '-initrd',
    result.initrd,
    '-append',
    'console=ttyS0 rdinit=/init panic=-1',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=20,
    )
    output = completed.stdout
  except subprocess.TimeoutExpired as error:
    output = error.stdout or b''
  assert b'SODS_BOOT_OK' in output, output.decode('utf-8', 'replace')[-2000:]


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None or shutil.which('grub-mkrescue') is None,
  reason='qemu-system-x86_64 and grub-mkrescue are required',
)
def test_qemu_boots_the_iso(tmp_path: Path) -> None:
  kernel = os.environ.get('SODS_TEST_KERNEL')
  rootfs = os.environ.get('SODS_TEST_ROOTFS')
  if not kernel or not rootfs:
    pytest.skip('set SODS_TEST_KERNEL and SODS_TEST_ROOTFS')
  result = build_image(
    output=tmp_path / 'image',
    kernel=kernel,
    rootfs=rootfs,
  )
  assert result.iso is not None
  command = [
    'qemu-system-x86_64',
    '-m',
    '256M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-cdrom',
    result.iso,
    '-boot',
    'd',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=30,
    )
    output = completed.stdout
  except subprocess.TimeoutExpired as error:
    output = error.stdout or b''
  assert b'SODS_BOOT_OK' in output, output.decode('utf-8', 'replace')[-2000:]


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None,
  reason='qemu-system-x86_64 is required',
)
def test_qemu_runs_the_service_manager(tmp_path: Path) -> None:
  kernel = os.environ.get('SODS_TEST_KERNEL')
  rootfs = os.environ.get('SODS_TEST_ROOTFS')
  if not kernel or not rootfs:
    pytest.skip('set SODS_TEST_KERNEL and SODS_TEST_ROOTFS')
  source = Path(rootfs)
  minimal = tmp_path / 'rootfs'
  (minimal / 'bin').mkdir(parents=True)
  for name in ('sh', 'sleep'):
    shutil.copy2(source / 'bin' / name, minimal / 'bin' / name)
  config = tmp_path / 'config'
  (config / 'etc/sods').mkdir(parents=True)
  (config / 'etc/sods/services').write_text(
    '1|greet|echo SODS_SERVICE_RAN\n', encoding='utf-8'
  )
  result = build_image(
    output=tmp_path / 'image',
    kernel=kernel,
    rootfs=minimal,
    config=config,
    make_iso=False,
  )
  command = [
    'qemu-system-x86_64',
    '-m',
    '256M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-kernel',
    result.kernel,
    '-initrd',
    result.initrd,
    '-append',
    'console=ttyS0 rdinit=/init panic=-1',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=20,
    )
    output = completed.stdout
  except subprocess.TimeoutExpired as error:
    output = error.stdout or b''
  text = output.decode('utf-8', 'replace')
  assert 'SODS_BOOT_OK' in text, text[-2000:]
  assert 'SODS_SERVICE_STARTED greet' in text, text[-2000:]
  assert 'SODS_SERVICE_RAN' in text, text[-2000:]
  assert 'SODS_SERVICES_OK' in text, text[-2000:]


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None,
  reason='qemu-system-x86_64 is required',
)
def test_qemu_runs_an_os_config_service(tmp_path: Path) -> None:
  kernel = os.environ.get('SODS_TEST_KERNEL')
  rootfs = os.environ.get('SODS_TEST_ROOTFS')
  if not kernel or not rootfs:
    pytest.skip('set SODS_TEST_KERNEL and SODS_TEST_ROOTFS')
  source = Path(rootfs)
  minimal = tmp_path / 'rootfs'
  (minimal / 'bin').mkdir(parents=True)
  for name in ('sh', 'sleep'):
    shutil.copy2(source / 'bin' / name, minimal / 'bin' / name)
  config = tmp_path / 'system.py'
  config.write_text(
    'from sods.core.text import Text\n'
    'from sods.system import OperatingSystem, Service\n'
    '\n'
    'OS = OperatingSystem(\n'
    "    hostname='qemu-os',\n"
    "    services=(Service('greet', Text('echo SODS_OS_SERVICE_RAN'),\n"
    '                      restart=True),),\n'
    ')\n',
    encoding='utf-8',
  )
  output = tmp_path / 'image'
  assert (
    main(
      [
        'system',
        'image',
        '--kernel',
        str(kernel),
        '--rootfs',
        str(minimal),
        '--output',
        str(output),
        '--os',
        str(config),
        '--store-dir',
        str(tmp_path / 'store'),
        '--db',
        str(tmp_path / 'db.sqlite'),
        '--state-dir',
        str(tmp_path / 'state'),
        '--no-iso',
      ]
    )
    == 0
  )
  assert (output / 'rootfs' / 'etc/hostname').read_text().strip() == 'qemu-os'
  command = [
    'qemu-system-x86_64',
    '-m',
    '256M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-kernel',
    str(kernel),
    '-initrd',
    str(output / 'initrd.cpio.gz'),
    '-append',
    'console=ttyS0 rdinit=/init panic=-1',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=20,
    )
    serial = completed.stdout
  except subprocess.TimeoutExpired as error:
    serial = error.stdout or b''
  text = serial.decode('utf-8', 'replace')
  assert 'SODS_BOOT_OK' in text, text[-2000:]
  assert 'SODS_SERVICE_STARTED greet' in text, text[-2000:]
  assert 'SODS_SERVICES_OK' in text, text[-2000:]
  assert text.count('SODS_OS_SERVICE_RAN') >= 2, text[-2000:]


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None,
  reason='qemu-system-x86_64 is required',
)
def test_qemu_boots_a_source_built_c_init(tmp_path: Path) -> None:
  cc = os.environ.get('SODS_TEST_CC')
  kernel = os.environ.get('SODS_TEST_KERNEL')
  rootfs = os.environ.get('SODS_TEST_ROOTFS')
  if not cc or not kernel or not rootfs:
    pytest.skip('set SODS_TEST_CC, SODS_TEST_KERNEL, and SODS_TEST_ROOTFS')
  source = Path(__file__).parents[1] / 'src/sods/init.c'
  init = tmp_path / 'cinit'
  subprocess.run(
    [
      cc,
      '-nostdlib',
      '-static',
      '-fno-pie',
      '-no-pie',
      '-fno-stack-protector',
      '-ffreestanding',
      '-O2',
      '-o',
      str(init),
      str(source),
    ],
    check=True,
    capture_output=True,
  )
  config = tmp_path / 'config'
  (config / 'etc/sods').mkdir(parents=True)
  (config / 'etc/sods/services').write_text(
    '1|greet|1|echo SODS_C_SERVICE\n', encoding='utf-8'
  )
  result = build_image(
    output=tmp_path / 'image',
    kernel=kernel,
    rootfs=rootfs,
    config=config,
    init=init,
    make_iso=False,
  )
  command = [
    'qemu-system-x86_64',
    '-m',
    '256M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-kernel',
    result.kernel,
    '-initrd',
    result.initrd,
    '-append',
    'console=ttyS0 rdinit=/init panic=-1',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=15,
    )
    serial = completed.stdout
  except subprocess.TimeoutExpired as error:
    serial = error.stdout or b''
  text = serial.decode('utf-8', 'replace')
  assert 'SODS_BOOT_OK' in text, text[-2000:]
  assert 'SODS_C_INIT' in text, text[-2000:]
  assert text.count('SODS_C_SERVICE') >= 2, text[-2000:]
  assert 'SODS_C_SERVICES_DONE' in text, text[-2000:]


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None,
  reason='qemu-system-x86_64 is required',
)
def test_qemu_runs_services_from_converted_userland(tmp_path: Path) -> None:
  cc = os.environ.get('SODS_TEST_CC')
  kernel = os.environ.get('SODS_TEST_KERNEL')
  userland = os.environ.get('SODS_TEST_USERLAND')
  if not cc or not kernel or not userland:
    pytest.skip('set SODS_TEST_CC, SODS_TEST_KERNEL, and SODS_TEST_USERLAND')
  packages = [Path(item) for item in userland.split(os.pathsep) if item]
  init = tmp_path / 'cinit'
  subprocess.run(
    [
      cc,
      '-nostdlib',
      '-static',
      '-fno-pie',
      '-no-pie',
      '-fno-stack-protector',
      '-ffreestanding',
      '-O2',
      '-o',
      str(init),
      str(Path(__file__).parents[1] / 'src/sods/init.c'),
    ],
    check=True,
    capture_output=True,
  )
  minimal = tmp_path / 'rootfs'
  (minimal / 'bin').mkdir(parents=True)
  (minimal / 'bin' / 'sh').write_text(
    '#!/bin/sh\necho SEED_SHELL_RAN\nexit 1\n', encoding='utf-8'
  )
  (minimal / 'bin' / 'sh').chmod(0o755)
  config = tmp_path / 'config'
  (config / 'etc/sods').mkdir(parents=True)
  (config / 'etc/sods/services').write_text(
    '1|probe|1|uname -s; echo CONVERTED_USERLAND\n', encoding='utf-8'
  )
  result = build_image(
    output=tmp_path / 'image',
    kernel=kernel,
    rootfs=minimal,
    config=config,
    init=init,
    userland=packages,
    make_iso=False,
  )
  command = [
    'qemu-system-x86_64',
    '-cpu',
    'max',
    '-m',
    '512M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-kernel',
    result.kernel,
    '-initrd',
    result.initrd,
    '-append',
    'console=ttyS0 rdinit=/init panic=-1',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=20,
    )
    serial = completed.stdout
  except subprocess.TimeoutExpired as error:
    serial = error.stdout or b''
  text = serial.decode('utf-8', 'replace')
  assert 'SODS_BOOT_OK' in text, text[-2000:]
  assert 'SODS_C_INIT' in text, text[-2000:]
  assert 'SEED_SHELL_RAN' not in text, text[-2000:]
  assert text.count('CONVERTED_USERLAND') >= 1, text[-2000:]
  assert 'Linux' in text, text[-2000:]
  assert 'SODS_C_SERVICES_DONE' in text, text[-2000:]


@pytest.mark.skipif(
  shutil.which('qemu-system-x86_64') is None,
  reason='qemu-system-x86_64 is required',
)
def test_qemu_runs_source_glibc_userland(tmp_path: Path) -> None:
  cc = os.environ.get('SODS_TEST_CC')
  kernel = os.environ.get('SODS_TEST_KERNEL')
  userland = os.environ.get('SODS_TEST_SEED_USERLAND')
  if not cc or not kernel or not userland:
    pytest.skip('set SODS_TEST_CC, SODS_TEST_KERNEL, and SODS_TEST_SEED_USERLAND')
  packages = [Path(item) for item in userland.split(os.pathsep) if item]
  init = tmp_path / 'cinit'
  subprocess.run(
    [
      cc,
      '-nostdlib',
      '-static',
      '-fno-pie',
      '-no-pie',
      '-fno-stack-protector',
      '-ffreestanding',
      '-O2',
      '-o',
      str(init),
      str(Path(__file__).parents[1] / 'src/sods/init.c'),
    ],
    check=True,
    capture_output=True,
  )
  minimal = tmp_path / 'rootfs'
  (minimal / 'bin').mkdir(parents=True)
  (minimal / 'bin' / 'sh').write_text(
    '#!/bin/sh\necho SEED_SHELL_RAN\nexit 1\n', encoding='utf-8'
  )
  (minimal / 'bin' / 'sh').chmod(0o755)
  config = tmp_path / 'config'
  (config / 'etc/sods').mkdir(parents=True)
  (config / 'etc/hostname').write_text('seed-userland\n', encoding='utf-8')
  (config / 'etc/sods/services').write_text(
    '1|alive|0|echo BASH_ALIVE > /dev/console\n'
    "1|sed|0|printf 'alpha\\nbeta\\n' | sed -n '2p' > /dev/console\n"
    "1|grep|0|printf 'alpha\\nbeta\\n' | grep beta > /dev/console\n"
    '1|tar|0|cd /etc && tar -cf /tmp/demo.tar hostname && '
    'tar -tf /tmp/demo.tar > /dev/console\n',
    encoding='utf-8',
  )
  result = build_image(
    output=tmp_path / 'image',
    kernel=kernel,
    rootfs=minimal,
    config=config,
    init=init,
    userland=packages,
    make_iso=False,
  )
  rootfs = Path(result.rootfs)
  assert list((rootfs / 'tmp/sods-seed-store').rglob('ld-linux-x86-64.so.2'))
  assert (rootfs / 'usr/lib/libc.so.6').is_file()
  assert (rootfs / 'usr/lib64/libc.so.6').is_file()
  command = [
    'qemu-system-x86_64',
    '-m',
    '512M',
    '-display',
    'none',
    '-monitor',
    'none',
    '-serial',
    'stdio',
    '-no-reboot',
    '-kernel',
    result.kernel,
    '-initrd',
    result.initrd,
    '-append',
    'console=ttyS0 rdinit=/init panic=-1',
  ]
  try:
    completed = subprocess.run(
      command,
      capture_output=True,
      stdin=subprocess.DEVNULL,
      check=False,
      timeout=20,
    )
    serial = completed.stdout
  except subprocess.TimeoutExpired as error:
    serial = error.stdout or b''
  text = serial.decode('utf-8', 'replace')
  assert 'SODS_BOOT_OK' in text, text[-2000:]
  assert 'SODS_C_INIT' in text, text[-2000:]
  assert 'BASH_ALIVE' in text, text[-2000:]
  assert text.count('beta') >= 2, text[-2000:]
  assert 'hostname' in text, text[-2000:]
  assert 'error while loading shared libraries' not in text, text[-2000:]
  assert 'SEED_SHELL_RAN' not in text, text[-2000:]
  assert 'SODS_C_SERVICES_DONE' in text, text[-2000:]
