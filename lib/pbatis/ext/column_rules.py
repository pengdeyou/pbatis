# ext/column_rules.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""列写入规则（跨语言行为规范 B14）。

**B14 唯一索引与零值**：唯一索引列的零值必须写 **NULL** —— 否则多条记录
会互相冲突（第一行占用唯一值，后续行全部写同一个零值 → 唯一约束冲突）。

零值口径与其它语言实现一致：数值 ``0``、布尔 ``False``、空串 ``""``；
``None`` 本身就是 NULL，不做处理。

用法：

.. code-block:: python

    from pbatis.ext.column_rules import zero_to_null

    class User(Base):
        __tablename__ = "user"

        id = mapped_column(Integer, primary_key=True)
        code = mapped_column(String(50), unique=True)

    zero_to_null(User)                 # 唯一列的零值自动写 NULL
    zero_to_null(User, "code")         # 只对指定列生效
"""

from __future__ import annotations

from typing import Any
from typing import Iterable
from typing import List
from typing import Optional

from .. import event
from .. import exc

__all__ = ["zero_to_null", "zero_value", "unique_columns"]


def zero_value(value: Any) -> bool:
    """判断是否为「零值」（数值 0 / 布尔 False / 空串）。"""
    if value is None:
        return False
    if isinstance(value, bool):
        return value is False
    if isinstance(value, (int, float)):
        return value == 0
    if isinstance(value, str):
        return value == ""
    return False


def unique_columns(model: type) -> List[str]:
    """取实体中带唯一约束的列（属性名）。"""
    mapper = getattr(model, "__mapper__", None)
    if mapper is None:
        return []
    names: List[str] = []
    table = mapper.local_table
    for column in table.columns:
        if column.unique:
            names.append(column.key)
    for constraint in table.constraints:
        if constraint.__class__.__name__ == "UniqueConstraint":
            for column in constraint.columns:
                if column.key not in names:
                    names.append(column.key)
    return names


def zero_to_null(model: type, *columns: str) -> None:
    """唯一索引列的零值写 NULL（B14）。

    :param model: 目标实体类
    :param columns: 指定列（属性名）；为空则自动取实体中所有唯一列
    """
    if model is None:
        raise exc.ArgumentError("实体不能为 None")
    names: Iterable[str] = columns or tuple(unique_columns(model))
    names = tuple(names)
    if not names:
        return

    def _before_insert(mapper, connection, target):
        _apply(target, names)

    def _before_update(mapper, connection, target):
        _apply(target, names)

    event.listen(model, "before_insert", _before_insert)
    event.listen(model, "before_update", _before_update)


def _apply(target, names) -> None:
    for name in names:
        if not hasattr(target, name):
            continue
        value = getattr(target, name)
        if zero_value(value):
            setattr(target, name, None)
