import typing
from typing import assert_type

from pybatis import create_engine
from pybatis import inspect
from pybatis.engine import Inspector
from pybatis.engine.base import Engine
from pybatis.engine.interfaces import ReflectedColumn

e = create_engine("sqlite://")

insp = inspect(e)

cols = insp.get_columns("some_table")

c1 = cols[0]

if typing.TYPE_CHECKING:
    assert_type(e, Engine)

    assert_type(insp, Inspector)

    assert_type(cols, list[ReflectedColumn])
