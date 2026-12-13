'''Tests for reading and hashing Nix/Guix ATerm derivations.'''

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sods.cli.main import main
from sods.drv.errors import DerivationFormatError
from sods.drv.guix import (
  GuixHasher,
  parse_derivation,
  serialize_derivation,
  unparse_derivation,
  verify,
)

DERIVATION = (
  'Derive([("out","/gnu/store/0123456789abcdfghijklmnpqrsvwxyz-demo-1.0",'
  '"","")],[("/gnu/store/0123456789abcdfghijklmnpqrsvwxyz-dep-1.0.drv",'
  '["out"])],[],'
  '"x86_64-linux","/bin/sh",["-c","echo hi"],'
  '[("PATH","/bin"),("out","/gnu/store/0123456789abcdfghijklmnpqrsvwxyz-demo-1.0")])'
)

HELLO_DRV = sorted(Path('/gnu/store').glob('*-hello-2.12.3.drv'))


def test_parse_and_roundtrip() -> None:
  derivation = parse_derivation(DERIVATION.encode())
  assert derivation.name == 'demo-1.0'
  assert derivation.system == 'x86_64-linux'
  assert derivation.args == ('-c', 'echo hi')
  inputs = {path: sorted(names) for path, names in derivation.inputs.items()}
  assert unparse_derivation(derivation, inputs, mask_outputs=False) == (
    DERIVATION.encode()
  )


def test_serialize_roundtrips_the_derivation() -> None:
  derivation = parse_derivation(DERIVATION.encode())
  assert serialize_derivation(derivation) == DERIVATION.encode()


def test_mask_outputs_empties_paths_and_env_values() -> None:
  derivation = parse_derivation(DERIVATION.encode())
  inputs = {path: sorted(names) for path, names in derivation.inputs.items()}
  masked = unparse_derivation(derivation, inputs, mask_outputs=True).decode()
  assert '"out","","",""' in masked
  assert '("out","")' in masked


def test_fixed_output_path_matches_a_guix_vector() -> None:
  # The hello-2.12.3 tarball from the pinned Guix commit.
  derivation = parse_derivation(
    b'Derive([("out",'
    b'"/gnu/store/npbzc99707868bg035x5l8a3rnbmhn6c-hello-2.12.3.tar.gz",'
    b'"sha256",'
    b'"0d5f60154382fee10b114a1c34e785d8b1f492073ae2d3a6f7b147687b366aa0")],'
    b'[],[],"x86_64-linux","builtin:download",[],[])'
  )
  paths = GuixHasher().output_paths(derivation)
  assert paths['out'].path == (
    '/gnu/store/npbzc99707868bg035x5l8a3rnbmhn6c-hello-2.12.3.tar.gz'
  )


@pytest.mark.skipif(not HELLO_DRV, reason='a Guix hello derivation is required')
def test_verify_a_real_guix_derivation(capsys: pytest.CaptureFixture[str]) -> None:
  assert main(['drv', 'guix', str(HELLO_DRV[0])]) == 0
  output = capsys.readouterr().out
  assert 'out:' in output
  assert '(OK)' in output


@pytest.mark.skipif(not HELLO_DRV, reason='a Guix hello derivation is required')
@pytest.mark.skipif(not HELLO_DRV, reason='a Guix hello derivation is required')
def test_emit_roundtrips_a_real_guix_derivation(
  capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
  data = HELLO_DRV[0].read_bytes()
  assert main(['drv', 'guix', str(HELLO_DRV[0]), '--emit']) == 0
  assert capsysbinary.readouterr().out == data


@pytest.mark.skipif(not HELLO_DRV, reason='a Guix hello derivation is required')
def test_verify_a_real_guix_derivation_json(
  capsys: pytest.CaptureFixture[str],
) -> None:
  assert main(['drv', 'guix', str(HELLO_DRV[0]), '--json']) == 0
  payload = json.loads(capsys.readouterr().out)
  assert payload['matches'] is True
  assert payload['outputs'][0]['declared'] == payload['outputs'][0]['computed']


@pytest.mark.skipif(not HELLO_DRV, reason='a Guix hello derivation is required')
def test_real_derivation_matches_on_verify() -> None:
  derivation = parse_derivation(HELLO_DRV[0].read_bytes())
  assert all(result.matches for result in verify(derivation))


def test_malformed_derivation_is_rejected() -> None:
  with pytest.raises(DerivationFormatError):
    parse_derivation(b'Derive([],[])')
