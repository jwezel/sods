'''The GNU build-system phases that mirror Guix's standard phases.'''

from __future__ import annotations

import io
import os
import subprocess
import tarfile
from pathlib import Path

from sods.pkgs.buildsystems import (
  BOOTSTRAP_SCRIPT,
  CMAKE_CONFIGURE_SCRIPT,
  CMAKE_ENVIRONMENT_SCRIPT,
  COMPRESS_DOCUMENTATION_SCRIPT,
  CONFIGURE_SCRIPT,
  FONT_INSTALL_SCRIPT,
  GNU_ENVIRONMENT_SCRIPT,
  GNU_OUT_OF_TREE_CONFIGURE_SCRIPT,
  GNU_OUT_OF_TREE_INSTALL_SCRIPT,
  INSTALL_SCRIPT,
  JAR_INSTALL_SCRIPT,
  MESON_CONFIGURE_SCRIPT,
  MESON_ENVIRONMENT_SCRIPT,
  OPENSSL_CONFIGURE_SCRIPT,
  PERL_BUILD_SCRIPT,
  PERL_CHECK_SCRIPT,
  PERL_CONFIGURE_SCRIPT,
  PERL_ENVIRONMENT_SCRIPT,
  PERL_INSTALL_SCRIPT,
  PYTHON_BUILD_ENVIRONMENT_SCRIPT,
  PYTHON_BUILD_SCRIPT,
  RUBY_GEM_INSTALL_SCRIPT,
  RUBY_GEM_UNPACK_SCRIPT,
  UNPACK_SCRIPT,
  cmake_build_system,
  font_build_system,
  gnu_build_system,
  gnu_out_of_tree_build_system,
  jar_build_system,
  meson_build_system,
  openssl_build_system,
  perl_build_system,
  ruby_gem_build_system,
  setuptools_build_system,
)
from sods.pkgs.packages.sqlite import sqlite
from sods.pkgs.packages.zlib import zlib
from sods.pkgs.phases import Shell


def test_gnu_phases_include_strip_and_documentation() -> None:
  names = gnu_build_system.phases.names()
  assert names[-4:] == (
    'strip',
    'make-dynamic-linker-cache',
    'install-license-files',
    'compress-documentation',
  )


def test_bootstrap_phase_runs_autoreconf_before_configure() -> None:
  names = gnu_build_system.phases.names()
  assert names.index('bootstrap') + 1 == names.index('configure')
  assert 'autoreconf -vif' in BOOTSTRAP_SCRIPT.value
  assert '[ -f configure.ac ]' in BOOTSTRAP_SCRIPT.value
  assert '[ -f configure.in ]' in BOOTSTRAP_SCRIPT.value


def test_bootstrap_phase_handles_configure_in(tmp_path: Path) -> None:
  '''Older autotools projects (CUnit) ship configure.in instead of configure.ac.'''
  tools = tmp_path / 'tools'
  tools.mkdir()
  autoreconf = tools / 'autoreconf'
  autoreconf.write_text(
    '#!/bin/sh\necho "#!/bin/sh\\nexit 0\\n" > configure\nchmod +x configure\n'
  )
  autoreconf.chmod(0o755)
  work = tmp_path / 'build'
  work.mkdir()
  (work / 'configure.in').write_text('AC_INIT([demo], [1])\nAC_OUTPUT\n')
  environment = dict(os.environ, PATH=f'{tools}:{os.environ["PATH"]}')
  result = subprocess.run(
    ['bash', '-e', '-c', BOOTSTRAP_SCRIPT.value],
    cwd=work,
    env=environment,
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
  assert (work / 'configure').is_file()


def test_bootstrap_phase_falls_back_to_autogen_script(tmp_path: Path) -> None:
  '''SWIG keeps its m4 macros in Tools/config and needs ./autogen.sh.'''
  tools = tmp_path / 'tools'
  tools.mkdir()
  autoreconf = tools / 'autoreconf'
  autoreconf.write_text('#!/bin/sh\necho "autoreconf: undefined macro" >&2\nexit 1\n')
  autoreconf.chmod(0o755)
  work = tmp_path / 'build'
  work.mkdir()
  (work / 'configure.ac').write_text('AC_INIT([demo], [1])\n')
  autogen = work / 'autogen.sh'
  autogen.write_text('#!/bin/sh\necho autogen > autogen.ran\n')
  autogen.chmod(0o755)
  environment = dict(os.environ, PATH=f'{tools}:{os.environ["PATH"]}')
  result = subprocess.run(
    ['bash', '-e', '-c', BOOTSTRAP_SCRIPT.value],
    cwd=work,
    env=environment,
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
  assert (work / 'autogen.ran').is_file()
  assert 'running autogen.sh' in result.stderr


def test_bootstrap_phase_fails_without_autogen_script(tmp_path: Path) -> None:
  tools = tmp_path / 'tools'
  tools.mkdir()
  autoreconf = tools / 'autoreconf'
  autoreconf.write_text('#!/bin/sh\nexit 1\n')
  autoreconf.chmod(0o755)
  work = tmp_path / 'build'
  work.mkdir()
  (work / 'configure.ac').write_text('AC_INIT([demo], [1])\n')
  environment = dict(os.environ, PATH=f'{tools}:{os.environ["PATH"]}')
  result = subprocess.run(
    ['bash', '-e', '-c', BOOTSTRAP_SCRIPT.value],
    cwd=work,
    env=environment,
    capture_output=True,
    text=True,
  )
  assert result.returncode != 0
  assert 'no autogen.sh' in result.stderr


def test_gnu_build_phase_uses_parallel_make_jobs() -> None:
  steps = gnu_build_system.phases.get('build').steps
  assert isinstance(steps[0], Shell)
  assert 'make -j"${SODS_JOBS:-1}"' in steps[0].script.value


def _tar_archive(path: Path, entries: dict[str, str]) -> Path:
  with tarfile.open(path, 'w:gz') as archive:
    for name, content in entries.items():
      data = content.encode()
      info = tarfile.TarInfo(name)
      info.size = len(data)
      archive.addfile(info, io.BytesIO(data))
  return path


def _run_unpack(
  tmp_path: Path, archive: Path, source_root: str | None = None
) -> subprocess.CompletedProcess[str]:
  work = tmp_path / 'work'
  work.mkdir()
  environment = {'PATH': os.environ['PATH'], 'src': str(archive)}
  if source_root is not None:
    environment['SODS_SOURCE_ROOT'] = source_root
  return subprocess.run(
    ['bash', '-e', '-c', UNPACK_SCRIPT.value + '\npwd'],
    cwd=work,
    env=environment,
    capture_output=True,
    text=True,
  )


def test_unpack_phase_handles_zip_archives() -> None:
  script = UNPACK_SCRIPT.value
  assert '*.zip)' in script
  assert 'unzip -q "$src"' in script


def test_unpack_pins_source_mtimes_to_source_date_epoch(tmp_path: Path) -> None:
  # Store paths carry mtime 1, which cp -a preserves; zip writers reject
  # timestamps before 1980.  Unpacking must raise old mtimes to
  # SOURCE_DATE_EPOCH (or its 1980-01-01 ZIP-floor default).
  archive = tmp_path / 'pkg-1.0.tar.gz'
  with tarfile.open(archive, 'w:gz') as writer:
    info = tarfile.TarInfo('pkg-1.0/file')
    data = b'x\n'
    info.size = len(data)
    info.mtime = 1
    writer.addfile(info, io.BytesIO(data))
  result = _run_unpack(tmp_path, archive)
  assert result.returncode == 0, result.stderr
  path = Path(result.stdout.strip()) / 'file'
  assert int(path.stat().st_mtime) == 315532800


def test_unpack_phase_enters_source_root() -> None:
  script = UNPACK_SCRIPT.value
  assert 'SODS_SOURCE_ROOT' in script
  assert 'cd "$SODS_SOURCE_ROOT"' in script


def test_unpack_keeps_the_archive_top_directory(tmp_path: Path) -> None:
  archive = _tar_archive(tmp_path / 'pkg-1.0.tar.gz', {'pkg-1.0/Makefile': 'all:\n'})
  result = _run_unpack(tmp_path, archive)
  assert result.returncode == 0, result.stderr
  assert Path(result.stdout.strip()).name == 'pkg-1.0'
  assert (Path(result.stdout.strip()) / 'Makefile').is_file()


def test_unpack_resolves_declared_source_root_below_the_archive_root(
  tmp_path: Path,
) -> None:
  # Nix keeps ``admin/runit-2.3.1`` relative to the unpack directory; stripping
  # the archive's top-level component made such roots unresolvable.
  archive = _tar_archive(
    tmp_path / 'runit-2.3.1.tar.gz', {'admin/runit-2.3.1/README': 'runit\n'}
  )
  result = _run_unpack(tmp_path, archive, 'admin/runit-2.3.1')
  assert result.returncode == 0, result.stderr
  work = Path(result.stdout.strip())
  assert work.parts[-2:] == ('admin', 'runit-2.3.1')
  assert (work / 'README').is_file()


def test_unpack_resolves_relative_source_root_below_the_archive_top_directory(
  tmp_path: Path,
) -> None:
  archive = _tar_archive(
    tmp_path / 'pkg-1.0.tar.gz', {'pkg-1.0/src/main.c': 'int main() {}\n'}
  )
  result = _run_unpack(tmp_path, archive, 'src')
  assert result.returncode == 0, result.stderr
  work = Path(result.stdout.strip())
  assert work.parts[-2:] == ('pkg-1.0', 'src')
  assert (work / 'main.c').is_file()


def test_unpack_reports_a_missing_source_root(tmp_path: Path) -> None:
  archive = _tar_archive(tmp_path / 'pkg-1.0.tar.gz', {'pkg-1.0/file': 'x\n'})
  result = _run_unpack(tmp_path, archive, 'missing')
  assert result.returncode != 0
  assert 'source root not found: missing' in result.stderr


def test_gnu_phases_configure_with_input_paths() -> None:
  assert 'PKG_CONFIG_PATH' in GNU_ENVIRONMENT_SCRIPT.value
  assert 'ACLOCAL_PATH' in GNU_ENVIRONMENT_SCRIPT.value
  assert 'CPATH' in GNU_ENVIRONMENT_SCRIPT.value
  assert 'LIBRARY_PATH' in GNU_ENVIRONMENT_SCRIPT.value
  assert 'PYTHONPATH' in GNU_ENVIRONMENT_SCRIPT.value
  assert 'lib/python*/site-packages' in GNU_ENVIRONMENT_SCRIPT.value
  steps = gnu_build_system.phases.get('configure').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is GNU_ENVIRONMENT_SCRIPT


def test_gnu_environment_exposes_host_aclocal_macros() -> None:
  script = GNU_ENVIRONMENT_SCRIPT.value
  assert 'for directory in /usr/share/aclocal /usr/local/share/aclocal; do' in script
  assert '[ -d "$directory" ]' in script


def test_gnu_environment_collects_xml_catalogs_from_inputs(tmp_path: Path) -> None:
  docbook = tmp_path / 'docbook'
  stylesheet = docbook / 'share' / 'xml' / 'docbook-xsl-nons'
  stylesheet.mkdir(parents=True)
  catalog = stylesheet / 'catalog.xml'
  catalog.write_text('<catalog/>', encoding='utf-8')
  probe = '\nprintf "%s" "$XML_CATALOG_FILES"'
  result = subprocess.run(
    ['bash', '-e', '-c', GNU_ENVIRONMENT_SCRIPT.value + probe],
    env={
      'PATH': os.environ['PATH'],
      'SODS_INPUTS': f'docbook-xsl-nons={docbook}\n',
    },
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
  assert str(catalog) in result.stdout.split()


def test_build_environment_keeps_libc_inputs_off_loader_path(tmp_path: Path) -> None:
  # A C library input on LD_LIBRARY_PATH breaks every host tool that starts
  # with the host dynamic loader (glibc-locales died in /bin/sh with
  # ``undefined symbol: __pointer_chk_guard, version GLIBC_PRIVATE``).
  libc_prefix = tmp_path / 'glibc'
  (libc_prefix / 'lib').mkdir(parents=True)
  (libc_prefix / 'lib' / 'libc.so.6').write_bytes(b'')
  dependency = tmp_path / 'dependency'
  (dependency / 'lib').mkdir(parents=True)
  (dependency / 'lib' / 'libfoo.so').write_bytes(b'')
  probe = '\nprintf "%s\\n%s\\n" "$LD_LIBRARY_PATH" "$LIBRARY_PATH"'
  for script in (
    GNU_ENVIRONMENT_SCRIPT,
    CMAKE_ENVIRONMENT_SCRIPT,
    MESON_ENVIRONMENT_SCRIPT,
    PYTHON_BUILD_ENVIRONMENT_SCRIPT,
  ):
    result = subprocess.run(
      ['bash', '-e', '-c', script.value + probe],
      env=dict(
        PATH=os.environ['PATH'],
        SODS_INPUTS=f'glibc={libc_prefix}\ndependency={dependency}\n',
      ),
      capture_output=True,
      text=True,
    )
    assert result.returncode == 0, result.stderr
    loader_path, library_path = result.stdout.splitlines()
    assert str(dependency / 'lib') in loader_path
    assert str(libc_prefix / 'lib') not in loader_path
    assert str(libc_prefix / 'lib') in library_path


def test_gnu_phases_configure_skips_missing_configure_script() -> None:
  steps = gnu_build_system.phases.get('configure').steps
  assert isinstance(steps[1], Shell)
  script = steps[1].script.value
  assert script.startswith('if [ -x ./configure ]; then\n')
  assert script.endswith('\nfi')
  assert './configure --prefix="$out"' in script


def test_gnu_phases_configure_expands_out_placeholders(tmp_path: Path) -> None:
  stub = tmp_path / 'configure'
  stub.write_text(
    '#!/bin/sh\nprintf "%s\\n" "$@" > marker\n',
    encoding='utf-8',
  )
  stub.chmod(0o755)
  result = subprocess.run(
    ['/bin/sh', '-c', CONFIGURE_SCRIPT.value],
    cwd=tmp_path,
    env={
      'PATH': os.environ['PATH'],
      'out': '/tmp/get-outer',
      'SODS_CONFIGURE_FLAGS': (
        '--with-fontrootdir=@OUT@/share/fonts/X11\n' '--enable-@OUT@-@OUT@\n'
      ),
    },
    capture_output=True,
    text=True,
    check=False,
  )
  assert result.returncode == 0, result.stderr
  recorded = (tmp_path / 'marker').read_text(encoding='utf-8').splitlines()
  assert '--prefix=/tmp/get-outer' in recorded
  assert '--with-fontrootdir=/tmp/get-outer/share/fonts/X11' in recorded
  assert '--enable-/tmp/get-outer-/tmp/get-outer' in recorded


def test_configure_scripts_expand_out_placeholders() -> None:
  for script in (
    CONFIGURE_SCRIPT,
    GNU_OUT_OF_TREE_CONFIGURE_SCRIPT,
    OPENSSL_CONFIGURE_SCRIPT,
    PERL_CONFIGURE_SCRIPT,
    CMAKE_CONFIGURE_SCRIPT,
    MESON_CONFIGURE_SCRIPT,
  ):
    assert '*@OUT@*) flag=${flag%%@OUT@*}$out${flag#*@OUT@} ;;' in script.value


def test_gnu_out_of_tree_phases_configure_and_build_in_build_directory(
  tmp_path: Path,
) -> None:
  names = gnu_out_of_tree_build_system.phases.names()
  assert names == gnu_build_system.phases.names()
  configure = gnu_out_of_tree_build_system.phases.get('configure').steps
  assert isinstance(configure[1], Shell)
  assert configure[1].script is GNU_OUT_OF_TREE_CONFIGURE_SCRIPT
  assert 'mkdir -p build' in GNU_OUT_OF_TREE_CONFIGURE_SCRIPT.value
  assert '../configure --prefix="$out"' in GNU_OUT_OF_TREE_CONFIGURE_SCRIPT.value
  build = gnu_out_of_tree_build_system.phases.get('build').steps
  assert isinstance(build[0], Shell)
  assert 'make -C build -j"${SODS_JOBS:-1}"' in build[0].script.value
  install = gnu_out_of_tree_build_system.phases.get('install').steps
  assert isinstance(install[0], Shell)
  assert install[0].script is GNU_OUT_OF_TREE_INSTALL_SCRIPT
  assert 'make -C build install "$@"' in install[0].script.value
  stub = tmp_path / 'configure'
  stub.write_text(
    '#!/bin/sh\nprintf "%s\\n" "$PWD" > marker\nprintf "%s\\n" "$@" >> marker\n',
    encoding='utf-8',
  )
  stub.chmod(0o755)
  result = subprocess.run(
    ['/bin/sh', '-c', GNU_OUT_OF_TREE_CONFIGURE_SCRIPT.value],
    cwd=tmp_path,
    env={
      'PATH': os.environ['PATH'],
      'out': str(tmp_path / 'out'),
      'SODS_CONFIGURE_FLAGS': '--enable-add-ons\n--with-headers=/headers/include\n',
    },
    capture_output=True,
    text=True,
    check=False,
  )
  assert result.returncode == 0, result.stderr
  recorded = (tmp_path / 'build' / 'marker').read_text(encoding='utf-8').splitlines()
  assert recorded[0] == str(tmp_path / 'build')
  assert '--prefix=' in recorded[1]
  assert '--enable-add-ons' in recorded
  assert '--with-headers=/headers/include' in recorded


def test_install_scripts_pass_install_flags_with_output_path(tmp_path: Path) -> None:
  '''Nixpkgs installFlags (for example glibc's sysconfdir=$(out)/etc) reach make.'''
  tools = tmp_path / 'tools'
  tools.mkdir()
  make = tools / 'make'
  make.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$PWD/make.args"\n')
  make.chmod(0o755)
  work = tmp_path / 'work'
  (work / 'build').mkdir(parents=True)
  out = tmp_path / 'out'
  environment = {
    'PATH': f'{tools}:{os.environ["PATH"]}',
    'out': str(out),
    'SODS_INSTALL_FLAGS': 'sysconfdir=@OUT@/etc\nDOCDIR=@OUT@/share/doc\n',
  }
  for script, directory in (
    (INSTALL_SCRIPT, work),
    (GNU_OUT_OF_TREE_INSTALL_SCRIPT, work),
  ):
    result = subprocess.run(
      ['/bin/sh', '-e', '-c', script.value],
      cwd=directory,
      env=environment,
      capture_output=True,
      text=True,
      check=False,
    )
    assert result.returncode == 0, result.stderr
    recorded = (directory / 'make.args').read_text(encoding='utf-8').splitlines()
    if script is INSTALL_SCRIPT:
      assert recorded == ['install', f'sysconfdir={out}/etc', f'DOCDIR={out}/share/doc']
    else:
      assert recorded == [
        '-C',
        'build',
        'install',
        f'sysconfdir={out}/etc',
        f'DOCDIR={out}/share/doc',
      ]


def test_openssl_phases_run_perl_configure_and_install_sw() -> None:
  assert openssl_build_system.phases.names() == (
    'unpack',
    'configure',
    'build',
    'install',
  )
  steps = openssl_build_system.phases.get('configure').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is GNU_ENVIRONMENT_SCRIPT
  assert isinstance(steps[1], Shell)
  script = steps[1].script.value
  # Prefer the perl supplied by the SODS inputs, falling back to the host.
  assert "sed -n 's/^perl=//p; s/^perl-[0-9][0-9.]*=//p'" in script
  assert 'command -v perl' in script
  assert './Configure "$target"' in script
  assert 'x86_64|amd64) target=linux-x86_64 ;;' in script
  assert '--prefix="$out" --libdir=lib' in script
  assert '--openssldir=etc/ssl shared' in script
  assert '$SODS_CONFIGURE_FLAGS' in script
  build = openssl_build_system.phases.get('build').steps[0]
  assert isinstance(build, Shell)
  assert 'make -j"${SODS_JOBS:-1}" PERL="$perl"' in build.script.value
  install = openssl_build_system.phases.get('install').steps[0]
  assert isinstance(install, Shell)
  assert 'make PERL="$perl" install_sw install_ssldirs' in install.script.value
  assert 'check' not in openssl_build_system.phases.names()


def test_python_build_script_bootstraps_in_tree_setuptools_without_pip() -> None:
  '''setuptools itself cannot run pip before its commands are installed.'''
  script = PYTHON_BUILD_SCRIPT.value
  assert '[ -f setuptools/build_meta.py ]' in script
  assert "grep -q 'backend-path' pyproject.toml" in script
  assert 'use_pip=' in script


def test_python_build_script_builds_pep517_backends_without_pip() -> None:
  '''flit_core and other in-tree backends cannot rely on pip or setuptools.'''
  script = PYTHON_BUILD_SCRIPT.value
  assert 'use_pep517=0' in script
  assert 'PEP517CHECK' in script
  assert 'PEP517BUILD' in script
  assert 'target.build_wheel(' in script
  assert 'target.build_sdist(' in script
  assert 'wheel.extractall(site)' in script


def test_setuptools_phases_install_without_pip_and_build_dist() -> None:
  assert setuptools_build_system.phases.names() == ('unpack', 'build')
  assert 'import pip' in PYTHON_BUILD_SCRIPT.value
  assert 'PYTHONPATH' in PYTHON_BUILD_SCRIPT.value
  assert 'lib/python*/site-packages' in PYTHON_BUILD_SCRIPT.value
  assert 'LIBRARY_PATH' in PYTHON_BUILD_SCRIPT.value
  assert 'CPATH' in PYTHON_BUILD_SCRIPT.value
  assert '--ignore-installed' in PYTHON_BUILD_SCRIPT.value
  assert 'setup.py install' in PYTHON_BUILD_SCRIPT.value
  assert 'setup.py sdist --dist-dir="$dist"' in PYTHON_BUILD_SCRIPT.value
  assert '${dist:-}' in PYTHON_BUILD_SCRIPT.value
  assert 'import setuptools' in PYTHON_BUILD_SCRIPT.value
  assert 'SETUPTOOLS_SCM_PRETEND_VERSION' in PYTHON_BUILD_SCRIPT.value
  assert 'pyproject.toml' in PYTHON_BUILD_SCRIPT.value
  assert 'setuptools_scm' in PYTHON_BUILD_SCRIPT.value
  assert 'SODS_VERSION' in PYTHON_BUILD_SCRIPT.value
  assert 'packaging.version import Version' in PYTHON_BUILD_SCRIPT.value
  assert "re.sub(r'[^A-Za-z0-9]+', '.', rest)" in PYTHON_BUILD_SCRIPT.value
  assert 'entry_points' in PYTHON_BUILD_SCRIPT.value
  assert "read_configuration('pyproject.toml', True)" in PYTHON_BUILD_SCRIPT.value
  assert 'use_pyproject=1' in PYTHON_BUILD_SCRIPT.value


def test_python_build_script_activates_setuptools_distutils_shim() -> None:
  '''Legacy setup.py scripts import distutils, dropped from Python 3.12.

  setuptools only aliases distutils from its distutils-precedence.pth, which
  does not run for a SODS input that is merely on PYTHONPATH, so setup.py must
  be launched through a wrapper that imports setuptools first.
  '''
  script = PYTHON_BUILD_SCRIPT.value
  assert 'run_setup_py() {' in script
  assert '"$python" -c "$SODS_SETUP_PY"' in script
  assert 'runpy.run_path(sys.argv[0], run_name="__main__")' in script
  assert 'import setuptools  # noqa: F401' in script
  assert 'run_setup_py setup.py sdist --dist-dir="$dist"' in script
  assert 'run_setup_py setup.py install' in script


def test_documentation_phase_compresses_man_and_info() -> None:
  script = COMPRESS_DOCUMENTATION_SCRIPT.value
  assert 'zstd -19' in script
  assert 'zstd-[^=]*=//p' in script
  assert '$zstd_input/bin/zstd' in script
  assert 'command -v zstd' not in script
  assert 'gzip --best --no-name' in script
  assert 'share/man' in script
  assert 'share/info/dir' in script


def test_environment_scripts_skip_libc_inputs() -> None:
  for script in (
    GNU_ENVIRONMENT_SCRIPT,
    CMAKE_ENVIRONMENT_SCRIPT,
    MESON_ENVIRONMENT_SCRIPT,
    PYTHON_BUILD_ENVIRONMENT_SCRIPT,
  ):
    assert '[ ! -e "$prefix/$directory/libc.so.6" ]' in script.value


def test_cmake_phases_configure_with_input_paths_and_flags() -> None:
  names = cmake_build_system.phases.names()
  assert names == ('unpack', 'configure', 'build', 'install')
  assert 'CMAKE_PREFIX_PATH' in CMAKE_ENVIRONMENT_SCRIPT.value
  assert 'PKG_CONFIG_PATH' in CMAKE_ENVIRONMENT_SCRIPT.value
  assert 'CPATH' in CMAKE_ENVIRONMENT_SCRIPT.value
  assert 'PYTHONPATH' in CMAKE_ENVIRONMENT_SCRIPT.value
  assert '$SODS_CONFIGURE_FLAGS' in CMAKE_CONFIGURE_SCRIPT.value
  assert 'cmake -S . -B build' in CMAKE_CONFIGURE_SCRIPT.value
  steps = cmake_build_system.phases.get('configure').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is CMAKE_ENVIRONMENT_SCRIPT
  build = cmake_build_system.phases.get('build').steps[0]
  assert isinstance(build, Shell)
  assert 'cmake --build build' in build.script.value
  assert '--parallel "${SODS_JOBS:-1}"' in build.script.value


def test_meson_phases_configure_compile_and_install() -> None:
  names = meson_build_system.phases.names()
  assert names == ('unpack', 'configure', 'build', 'install')
  assert 'meson setup build --prefix="$out"' in MESON_CONFIGURE_SCRIPT.value
  assert 'PKG_CONFIG_PATH' in MESON_ENVIRONMENT_SCRIPT.value
  assert 'CPATH' in MESON_ENVIRONMENT_SCRIPT.value
  assert 'LIBRARY_PATH' in MESON_ENVIRONMENT_SCRIPT.value
  assert 'PYTHONPATH' in MESON_ENVIRONMENT_SCRIPT.value
  assert 'BOOST_INCLUDEDIR' in MESON_ENVIRONMENT_SCRIPT.value
  assert 'BOOST_LIBRARYDIR' in MESON_ENVIRONMENT_SCRIPT.value
  steps = meson_build_system.phases.get('configure').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is MESON_ENVIRONMENT_SCRIPT
  build = meson_build_system.phases.get('build').steps[0]
  assert isinstance(build, Shell)
  assert 'meson compile -C build' in build.script.value


def test_zlib_and_sqlite_split_their_static_libraries() -> None:
  for package, library in ((zlib, 'libz.a'), (sqlite, 'libsqlite3.a')):
    assert package.outputs == ('out', 'static')
    assert 'move-static-library' in package.effective_phases.names()
    steps = package.effective_phases.get('move-static-library').steps
    assert isinstance(steps[0], Shell)
    assert library in steps[0].script.value
    assert '$static' in steps[0].script.value


def test_font_build_system_installs_fonts_and_webfonts() -> None:
  assert font_build_system.phases.names() == ('unpack', 'install')
  script = FONT_INSTALL_SCRIPT.value
  assert 'share/fonts/truetype' in script
  assert 'share/fonts/opentype' in script
  assert '$webfont/share/fonts/woff' in script
  assert 'webfont output missing' not in script
  assert 'if [ "${dontInstallFonts:-}" != 1 ]; then' in script
  assert 'dontInstallWebfonts' in script
  assert 'rm -rf __MACOSX' in script
  steps = font_build_system.phases.get('install').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is FONT_INSTALL_SCRIPT


def test_perl_build_system_configures_modules_and_exports_perl5lib(
  tmp_path: Path,
) -> None:
  assert perl_build_system.phases.names() == (
    'unpack',
    'configure',
    'build',
    'check',
    'install',
    'strip',
  )
  steps = perl_build_system.phases.get('configure').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is PERL_ENVIRONMENT_SCRIPT
  assert PERL_ENVIRONMENT_SCRIPT.value.startswith(GNU_ENVIRONMENT_SCRIPT.value)
  assert 'lib/perl5' in PERL_ENVIRONMENT_SCRIPT.value
  assert 'PERL5LIB' in PERL_ENVIRONMENT_SCRIPT.value
  assert 'export PERL_MM_USE_DEFAULT=1' in PERL_ENVIRONMENT_SCRIPT.value
  configure = PERL_CONFIGURE_SCRIPT.value
  assert 'if [ -f Makefile.PL ]; then' in configure
  assert 'Makefile.PL INSTALL_BASE="$out"' in configure
  assert 'Build.PL --install_base "$out"' in configure
  assert '$SODS_CONFIGURE_FLAGS' in configure
  assert 'no perl interpreter found' in configure
  assert 'make -j"${SODS_JOBS:-1}"' in PERL_BUILD_SCRIPT.value
  assert '"$perl" Build' in PERL_BUILD_SCRIPT.value
  assert 'make test' in PERL_CHECK_SCRIPT.value
  assert '"$perl" Build test' in PERL_CHECK_SCRIPT.value
  assert 'make install' in PERL_INSTALL_SCRIPT.value
  assert '"$perl" Build install' in PERL_INSTALL_SCRIPT.value

  interpreter = tmp_path / 'perl-root'
  (interpreter / 'bin').mkdir(parents=True)
  module = tmp_path / 'module'
  arch = module / 'lib' / 'perl5' / '5.42.3' / 'x86_64-linux'
  arch.mkdir(parents=True)
  # Module directories inside lib/perl5 must not be added to PERL5LIB: a
  # directory like 5.42.3/Net would make ``use Config`` load Net/Config.pm.
  module_dir = module / 'lib' / 'perl5' / '5.42.3' / 'Net'
  module_dir.mkdir()
  log = tmp_path / 'perl.log'
  perl = interpreter / 'bin' / 'perl'
  perl.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{log}"\n')
  perl.chmod(0o755)
  work = tmp_path / 'work'
  work.mkdir()
  (work / 'Makefile.PL').write_text('# Makefile.PL\n')
  out = tmp_path / 'out'
  script = (
    PERL_ENVIRONMENT_SCRIPT.value
    + '\n'
    + PERL_CONFIGURE_SCRIPT.value
    + '\nprintf "%s\\n" "$PERL5LIB"'
  )
  result = subprocess.run(
    ['bash', '-e', '-c', script],
    cwd=work,
    env=dict(
      os.environ,
      out=str(out),
      SODS_INPUTS=f'perl={interpreter}\nCapture-Tiny={module}\n',
      SODS_CONFIGURE_FLAGS='--no-line-length',
    ),
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
  assert log.read_text().splitlines() == [
    'Makefile.PL',
    f'INSTALL_BASE={out}',
    '--no-line-length',
  ]
  assert str(module / 'lib' / 'perl5') in result.stdout
  assert str(arch) in result.stdout
  assert str(module_dir) not in result.stdout


def test_perl_build_system_builds_module_build_packages(tmp_path: Path) -> None:
  interpreter = tmp_path / 'perl-root'
  (interpreter / 'bin').mkdir(parents=True)
  log = tmp_path / 'perl.log'
  perl = interpreter / 'bin' / 'perl'
  perl.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{log}"\n')
  perl.chmod(0o755)
  work = tmp_path / 'work'
  work.mkdir()
  (work / 'Build').write_text('#!/usr/bin/perl\n')
  script = (
    PERL_BUILD_SCRIPT.value
    + '\n'
    + PERL_CHECK_SCRIPT.value
    + '\n'
    + PERL_INSTALL_SCRIPT.value
  )
  result = subprocess.run(
    ['bash', '-e', '-c', script],
    cwd=work,
    env=dict(
      os.environ,
      out=str(tmp_path / 'out'),
      SODS_INPUTS=f'perl={interpreter}\n',
    ),
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
  assert log.read_text().splitlines() == ['Build', 'Build', 'test', 'Build', 'install']


def test_jar_build_system_installs_prebuilt_jar() -> None:
  assert jar_build_system.phases.names() == ('install',)
  script = JAR_INSTALL_SCRIPT.value
  assert 'mkdir -p "$out/share/java"' in script
  assert 'ln -s "$src"' in script
  steps = jar_build_system.phases.get('install').steps
  assert isinstance(steps[0], Shell)
  assert steps[0].script is JAR_INSTALL_SCRIPT


def test_ruby_gem_build_system_unpacks_installs_and_wraps(tmp_path: Path) -> None:
  assert ruby_gem_build_system.phases.names() == ('unpack', 'install')
  unpack_steps = ruby_gem_build_system.phases.get('unpack').steps
  assert isinstance(unpack_steps[0], Shell)
  assert unpack_steps[0].script is RUBY_GEM_UNPACK_SCRIPT
  install_steps = ruby_gem_build_system.phases.get('install').steps
  assert isinstance(install_steps[0], Shell)
  assert install_steps[0].script is RUBY_GEM_INSTALL_SCRIPT
  assert 'data.tar.gz' in RUBY_GEM_UNPACK_SCRIPT.value
  assert 'lib/ruby/site_ruby' in RUBY_GEM_INSTALL_SCRIPT.value
  assert 'RUBYLIB' in RUBY_GEM_INSTALL_SCRIPT.value

  interpreter = tmp_path / 'ruby-root'
  (interpreter / 'bin').mkdir(parents=True)
  log = tmp_path / 'ruby.log'
  ruby = interpreter / 'bin' / 'ruby'
  ruby.write_text(
    f'#!/bin/sh\nprintf "%s\\n" "$RUBYLIB" > "{log}"\n'
    f'printf "%s\\n" "$@" >> "{log}"\nprintf "demo\\n"\n'
  )
  ruby.chmod(0o755)
  dependency = tmp_path / 'treetop'
  (dependency / 'lib' / 'ruby' / 'site_ruby').mkdir(parents=True)
  (dependency / 'bin').mkdir(parents=True)

  data = io.BytesIO()
  with tarfile.open(fileobj=data, mode='w:gz') as archive:
    for name, content in (
      ('lib/demo.rb', "puts 'demo'\n"),
      ('bin/demo', "#!/usr/bin/env ruby\nputs 'demo'\n"),
      ('exe/demo_exe', "#!/usr/bin/env ruby\nputs 'demo-exe'\n"),
      ('data/demo.marshal.gz', 'demo-data'),
    ):
      info = tarfile.TarInfo(name)
      payload = content.encode()
      info.size = len(payload)
      archive.addfile(info, io.BytesIO(payload))
  data.seek(0)
  gem = tmp_path / 'demo-1.0.gem'
  with tarfile.open(gem, mode='w') as archive:
    info = tarfile.TarInfo('data.tar.gz')
    payload = data.read()
    info.size = len(payload)
    archive.addfile(info, io.BytesIO(payload))

  work = tmp_path / 'work'
  work.mkdir()
  out = tmp_path / 'out'
  environment = dict(
    os.environ,
    out=str(out),
    src=str(gem),
    SODS_SOURCE_KIND='tarball',
    SODS_INPUTS=f'ruby={interpreter}\ntreetop={dependency}\n',
  )
  result = subprocess.run(
    [
      'bash',
      '-e',
      '-c',
      RUBY_GEM_UNPACK_SCRIPT.value + '\n' + RUBY_GEM_INSTALL_SCRIPT.value,
    ],
    cwd=work,
    env=environment,
    capture_output=True,
    text=True,
  )
  assert result.returncode == 0, result.stderr
  assert (out / 'lib' / 'ruby' / 'site_ruby' / 'demo.rb').is_file()
  assert (out / 'lib' / 'demo.rb').is_symlink()
  assert (out / 'lib' / 'ruby' / 'data' / 'demo.marshal.gz').is_file()
  wrapper = out / 'bin' / 'demo'
  assert wrapper.is_file()
  exe_wrapper = out / 'bin' / 'demo_exe'
  assert exe_wrapper.is_file()
  assert f'{out}/libexec/demo_exe' in exe_wrapper.read_text()
  wrapper_text = wrapper.read_text()
  assert 'PATH=' in wrapper_text
  assert f'PATH={interpreter}/bin:{dependency}/bin${{PATH:+:$PATH}}' in wrapper_text
  run = subprocess.run([str(wrapper)], capture_output=True, text=True)
  assert run.returncode == 0, run.stderr
  assert run.stdout == 'demo\n'
  lines = log.read_text().splitlines()
  assert lines == [
    f'{dependency}/lib/ruby/site_ruby:{out}/lib/ruby/site_ruby',
    f'{out}/libexec/demo',
  ]
