from typing import Any

from pybatis import JSON
from pybatis import Select
from pybatis.ext.compiler import compiles
from pybatis.ext.mutable import MutableDict
from pybatis.ext.mutable import MutableList
from pybatis.sql.compiler import SQLCompiler


@compiles(Select[Any], "my_cool_driver")
def go(sel: Select[Any], compiler: SQLCompiler, **kw: Any) -> str:
    return "select 42"


MutableList.as_mutable(JSON)
MutableDict.as_mutable(JSON())
