from __future__ import annotations

import pytest

from sods.core.hashing import sha256
from sods.drv.errors import InvalidOutput
from sods.drv.output import Output, OutputKind


def test_input_addressed_output() -> None:
  output = Output('out')
  assert output.kind is OutputKind.INPUT_ADDRESSED
  assert output.hash is None


def test_fixed_output_requires_a_hash() -> None:
  with pytest.raises(InvalidOutput):
    Output('out', OutputKind.FIXED)
  output = Output('out', OutputKind.FIXED, sha256(b'payload'))
  assert output.hash == sha256(b'payload')


def test_input_addressed_output_rejects_a_hash() -> None:
  with pytest.raises(InvalidOutput):
    Output('out', OutputKind.INPUT_ADDRESSED, sha256(b'payload'))


def test_content_addressed_outputs_are_deferred() -> None:
  with pytest.raises(InvalidOutput):
    Output('out', OutputKind.CONTENT_ADDRESSED)


def test_only_fixed_outputs_can_be_recursive() -> None:
  with pytest.raises(InvalidOutput):
    Output('out', recursive=True)
  assert Output('out', OutputKind.FIXED, sha256(b'x'), recursive=True).recursive


def test_output_names_are_validated() -> None:
  with pytest.raises(InvalidOutput):
    Output('bad/name')
  with pytest.raises(InvalidOutput):
    Output('')
