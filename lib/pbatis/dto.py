# dto.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""行到轻量对象的映射：只读查询不必构造 ORM 实例。

ORM 实例为了脏检查、identity map 与关系加载，每行都要建一套状态对象。
报表、列表、导出这类只读查询用不到这些，把行映射成 ``__slots__`` 的普通对象
就够了，单行成本能降到亚微秒级。

用法::

    from pbatis import create_engine, select, dto


    @dto
    class UserOut:
        id: int
        name: str


    rows = session.execute(select(User.id, User.name)).dtos(UserOut)

字段按查询列的先后顺序赋值；列名与字段名一致但顺序不同，会按名字重排；
有字段在结果集里找不到就抛 ``TypeError``，不静默留空。

.. versionadded:: 1.2
"""

from __future__ import annotations

import dataclasses
import typing as t

__all__ = ["DTO", "dto", "map_rows"]

_T = t.TypeVar("_T", bound="DTO")
_TCls = t.TypeVar("_TCls", bound=type)
#: ``map_rows`` 的返回类型：``@dto`` 生成的类并不继承 :class:`DTO`，
#: 所以这里不能把类型变量绑到 DTO 上，否则任何 ``map_rows(Row, ...)`` 都报类型不符。
_R = t.TypeVar("_R")


class DTO:
    """``@dto`` 生成的类的基类，提供 ``from_rows`` / ``to_dict``。

    一般不用直接继承它，用装饰器就行::

        @dto
        class Row:
            id: int
    """

    __slots__ = ()

    #: 由装饰器填入的字段名（声明顺序）
    _dto_fields: t.ClassVar[tuple[str, ...]] = ()

    @classmethod
    def from_row(cls: t.Type[_T], row: t.Sequence[t.Any]) -> _T:
        """按字段声明顺序，从一行元组构造。"""
        return cls(*row)

    @classmethod
    def from_rows(
        cls: t.Type[_T], rows: t.Iterable[t.Sequence[t.Any]]
    ) -> list[_T]:
        """批量构造，返回列表。"""
        return [cls(*row) for row in rows]

    def to_dict(self) -> dict[str, t.Any]:
        """转成字典（``__slots__`` 类没有 ``__dict__``，所以显式取）。"""
        return {name: getattr(self, name) for name in self._dto_fields}

    @classmethod
    def keys(cls) -> tuple[str, ...]:
        """字段名，按声明顺序。"""
        return cls._dto_fields

    def __repr__(self) -> str:
        body = ", ".join(f"{n}={getattr(self, n)!r}" for n in self._dto_fields)
        return f"{type(self).__name__}({body})"


@t.dataclass_transform()
def dto(
    cls: _TCls | None = None,
    /,
    *,
    frozen: bool = False,
    kw_only: bool = False,
) -> t.Any:
    """把一个普通类变成只读行对象：``__slots__`` + 位置参数 ``__init__``。

    等价于 ``dataclasses.dataclass(slots=True)`` 再挂上 :class:`DTO` 的几个
    方法，区别只是省掉一层继承：类本身不带 ORM 基类，也不进 mapper 注册表。

    .. versionadded:: 1.2
    """

    def wrap(target: _TCls) -> _TCls:
        built: t.Any = dataclasses.dataclass(
            target, slots=True, frozen=frozen, kw_only=kw_only
        )
        # 动态挂方法：对 Any 赋值，省掉逐条 ``# type: ignore``
        built._dto_fields = tuple(f.name for f in dataclasses.fields(built))
        built.from_row = classmethod(t.cast("t.Any", DTO.from_row).__func__)
        built.from_rows = classmethod(t.cast("t.Any", DTO.from_rows).__func__)
        built.to_dict = DTO.to_dict
        built.keys = classmethod(t.cast("t.Any", DTO.keys).__func__)
        built.__repr__ = DTO.__repr__
        return t.cast("_TCls", built)

    if cls is None:
        return wrap
    return wrap(cls)


def map_rows(
    dto_class: type[_R],
    rows: t.Iterable[t.Sequence[t.Any]],
    keys: t.Sequence[str],
) -> list[_R]:
    """按结果集列名把行装进 ``dto_class``。

    列名与字段名完全同序时走位置解包（最快），否则按名字重排；有字段在结果集里
    找不到就抛 ``TypeError``——静默补 ``None`` 只会让 bug 跑到更远的地方。

    .. versionadded:: 1.2
    """
    fields = t.cast("t.Any", dto_class)._dto_fields
    mapping = tuple(keys)

    if mapping == fields:
        return [dto_class(*row) for row in rows]

    if set(fields) - set(mapping):
        missing = ", ".join(sorted(set(fields) - set(mapping)))
        raise TypeError(
            f"{dto_class.__name__} needs column(s) {missing},"
            f" but the query returned {', '.join(mapping)}"
        )

    index = tuple(mapping.index(name) for name in fields)
    start = index[0]
    if index == tuple(range(start, start + len(fields))):
        end = start + len(fields)
        return [dto_class(*row[start:end]) for row in rows]

    return [dto_class(*(row[i] for i in index)) for row in rows]
