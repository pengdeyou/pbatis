import typing
from typing import assert_type

from pbatis import create_engine
from pbatis import inspect
from pbatis.engine import Inspector
from pbatis.engine.base import Engine
from pbatis.engine.interfaces import ReflectedColumn

e = create_engine("sqlite://")

insp = inspect(e)

cols = insp.get_columns("some_table")

c1 = cols[0]

if typing.TYPE_CHECKING:
    assert_type(e, Engine)

    assert_type(insp, Inspector)

    assert_type(cols, list[ReflectedColumn])
