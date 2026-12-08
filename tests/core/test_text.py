from __future__ import annotations

import pytest

from sods.core.errors import ContextLostError
from sods.core.storepath import StorePath
from sods.core.text import Text

ZERO_HASH = '0' * 32
OUT = StorePath(ZERO_HASH, 'hello-2.12.3')


def test_a_store_path_becomes_text_with_itself_as_context() -> None:
  text = Text() / OUT
  assert str(text) == str(OUT)
  assert text.references == frozenset({OUT})


def test_join_and_concatenation_union_context() -> None:
  text = Text('/build') / 'src' / OUT / 'bin/hello' + '-wrapped'
  assert str(text) == f'{OUT}/bin/hello-wrapped'
  assert text.references == frozenset({OUT})


def test_absolute_joins_replace_the_left_hand_side() -> None:
  relative = Text('/build') / 'src'
  assert str(relative) == '/build/src'
  assert str(relative / OUT) == str(OUT)


def test_fmt_interpolates_and_keeps_context() -> None:
  text = Text('/build').fmt('{out}/bin/{name}', out=OUT, name='hello')
  assert str(text) == f'{OUT}/bin/hello'
  assert text.references == frozenset({OUT})


def test_fmt_keeps_the_receivers_context() -> None:
  base = Text('/prefix', frozenset({OUT}))
  text = base.fmt('/{number:03d}', number=7)
  assert str(text) == '/007'
  assert text.references == frozenset({OUT})


def test_fmt_honours_escaped_braces() -> None:
  assert str(Text().fmt('{{literal}}')) == '{literal}'


def test_format_operations_refuse_to_drop_context() -> None:
  text = Text('value', frozenset({OUT}))
  with pytest.raises(ContextLostError):
    format(text, '')
  with pytest.raises(ContextLostError):
    _ = f'{text}'
  with pytest.raises(ContextLostError):
    '{}'.format(text)


def test_fmt_refuses_conversions() -> None:
  with pytest.raises(ContextLostError):
    Text().fmt('{value!r}', value='x')


def test_equality_includes_context() -> None:
  reference = StorePath('1' * 32, 'other')
  assert Text('same', frozenset({OUT})) != Text('same', frozenset({reference}))
  assert Text('same', frozenset({OUT})) == Text('same', frozenset({OUT}))


def test_str_is_the_explicit_escape_hatch() -> None:
  text = Text('value', frozenset({OUT}))
  assert str(text) == 'value'
  assert isinstance(str(text), str)
