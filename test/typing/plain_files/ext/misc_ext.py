from typing import Any

from pbatis import JSON
from pbatis import Select
from pbatis.ext.compiler import compiles
from pbatis.ext.mutable import MutableDict
from pbatis.ext.mutable import MutableList
from pbatis.sql.compiler import SQLCompiler


@compiles(Select[Any], "my_cool_driver")
def go(sel: Select[Any], compiler: SQLCompiler, **kw: Any) -> str:
    return "select 42"


MutableList.as_mutable(JSON)
MutableDict.as_mutable(JSON())
