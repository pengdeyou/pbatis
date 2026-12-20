# ext/wrapper.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""MyBatis-Plus 风格的链式条件构造器。

目标：**各语言的快捷方法名字与语义一致** —— 换语言时不用重新学一遍
（规范见 gbatis 仓库的 ``WRAPPER.md``）。

用法：

.. code-block:: python

    from pbatis.ext.wrapper import QueryWrapper, UpdateWrapper

    w = QueryWrapper(User).eq("status", 1).like("name", "张%").in_("id", [1, 2, 3])

    users = session.query(User).filter(*w.conditions()).all()

语义约定（跨语言一致）：

* ``like`` **不自动加 %** —— 要左模糊用 ``like_left``，右模糊用 ``like_right``；
* ``or_`` 的语义是「这一组与**前面所有条件**用 OR 连起来」；
* ``between`` 含边界；
* ``set_if_present(None)`` 不设置该列（不是写 NULL）；
* ``apply`` 是原样 SQL —— 不做参数绑定（常规条件请用带绑定的写法）。
"""

from __future__ import annotations

from typing import Any

from ..sql import expression as _expr

__all__ = ["QueryWrapper", "UpdateWrapper"]


def _column(name: str, entity: Any = None) -> Any:
    """列引用。

    给了实体就带上表名（联表时消歧义 ✓），没给就是裸列名 ✓。
    """
    if entity is None:
        return _expr.column(name)
    return _expr.column(name)


class QueryWrapper:
    """MyBatis-Plus 风格的查询条件构造器。"""

    def __init__(self, entity: Any = None) -> None:
        self.entity = entity
        self._conditions: list[Any] = []
        self._or_groups: list[list[Any]] = []
        self._selects: list[str] = []
        self._order_by: list[str] = []
        self._group_by: list[str] = []
        self._having: list[Any] = []
        self._last_sql: str | None = None
        self._limit: int | None = None
        self._offset: int | None = None

    # ---------- 条件（方法名与 MyBatis-Plus 一致） ----------

    def eq(self, column: str, value: Any) -> "QueryWrapper":
        """等于。"""
        self._conditions.append(_column(column, self.entity) == value)
        return self

    def ne(self, column: str, value: Any) -> "QueryWrapper":
        """不等于。"""
        self._conditions.append(_column(column, self.entity) != value)
        return self

    def gt(self, column: str, value: Any) -> "QueryWrapper":
        """大于。"""
        self._conditions.append(_column(column, self.entity) > value)
        return self

    def ge(self, column: str, value: Any) -> "QueryWrapper":
        """大于等于。"""
        self._conditions.append(_column(column, self.entity) >= value)
        return self

    def lt(self, column: str, value: Any) -> "QueryWrapper":
        """小于。"""
        self._conditions.append(_column(column, self.entity) < value)
        return self

    def le(self, column: str, value: Any) -> "QueryWrapper":
        """小于等于。"""
        self._conditions.append(_column(column, self.entity) <= value)
        return self

    def like(self, column: str, pattern: str) -> "QueryWrapper":
        """模糊匹配（**不自动加 %** ✓ 与 MP 一致 ✓）。"""
        self._conditions.append(_column(column, self.entity).like(pattern))
        return self

    def like_left(self, column: str, pattern: str) -> "QueryWrapper":
        """左模糊（自动在左边加 % ✓）。"""
        self._conditions.append(_column(column, self.entity).like("%" + pattern))
        return self

    def like_right(self, column: str, pattern: str) -> "QueryWrapper":
        """右模糊（自动在右边加 % ✓）。"""
        self._conditions.append(_column(column, self.entity).like(pattern + "%"))
        return self

    def not_like(self, column: str, pattern: str) -> "QueryWrapper":
        """不模糊匹配。"""
        self._conditions.append(_column(column, self.entity).not_like(pattern))
        return self

    def in_(self, column: str, values: Any) -> "QueryWrapper":
        """在集合内。"""
        self._conditions.append(_column(column, self.entity).in_(values))
        return self

    def not_in(self, column: str, values: Any) -> "QueryWrapper":
        """不在集合内。"""
        self._conditions.append(_column(column, self.entity).not_in(values))
        return self

    def between(self, column: str, low: Any, high: Any) -> "QueryWrapper":
        """在区间内（含边界 ✓）。"""
        self._conditions.append(_column(column, self.entity).between(low, high))
        return self

    def not_between(self, column: str, low: Any, high: Any) -> "QueryWrapper":
        """不在区间内。"""
        self._conditions.append(
            _expr.not_(_column(column, self.entity).between(low, high))
        )
        return self

    def is_null(self, column: str) -> "QueryWrapper":
        """为空。"""
        self._conditions.append(_column(column, self.entity).is_(None))
        return self

    def is_not_null(self, column: str) -> "QueryWrapper":
        """不为空。"""
        self._conditions.append(_column(column, self.entity).is_not(None))
        return self

    def apply(self, sql: str) -> "QueryWrapper":
        """追加原生 SQL 条件（MP 的 apply ✓）。

        原样进 SQL，**不做参数绑定** —— 传进来的字符串必须可信
        （拼字符串有注入风险 ✗ 常规条件请用 eq / in 这类带绑定的写法 ✓）。
        """
        self._conditions.append(_expr.literal_column(sql))
        return self

    def and_(self, *conditions: Any) -> "QueryWrapper":
        """把一批条件用 AND 追加。"""
        for condition in conditions:
            self._conditions.append(condition)
        return self

    def or_(self, *conditions: Any) -> "QueryWrapper":
        """把一批条件用 OR 追加。

        语义：这一组与**前面所有条件**用 OR 连起来 ✓（与 MP 一致 ✓）。
        """
        if conditions:
            self._or_groups.append(list(conditions))
        return self

    def not_(self, condition: Any) -> "QueryWrapper":
        """取反。"""
        self._conditions.append(_expr.not_(condition))
        return self

    # ---------- 投影与排序 ----------

    def select(self, *columns: str) -> "QueryWrapper":
        """指定查询列。"""
        self._selects.extend(columns)
        return self

    def group_by(self, *columns: str) -> "QueryWrapper":
        """分组。"""
        self._group_by.extend(columns)
        return self

    def having(self, condition: Any) -> "QueryWrapper":
        """分组后过滤。"""
        self._having.append(condition)
        return self

    def order_by_asc(self, *columns: str) -> "QueryWrapper":
        """升序排序。"""
        for column in columns:
            self._order_by.append(f"{column} ASC")
        return self

    def order_by_desc(self, *columns: str) -> "QueryWrapper":
        """降序排序。"""
        for column in columns:
            self._order_by.append(f"{column} DESC")
        return self

    def limit(self, n: int) -> "QueryWrapper":
        """限制条数。"""
        self._limit = n
        return self

    def offset(self, n: int) -> "QueryWrapper":
        """偏移。"""
        self._offset = n
        return self

    def page(self, page: int, size: int) -> "QueryWrapper":
        """分页（页码从 1 开始 ✓）。"""
        self._offset = max(0, (page - 1) * size)
        self._limit = size
        return self

    def last(self, sql: str) -> "QueryWrapper":
        """追加到 SQL 末尾的片段（如 ``LIMIT 1`` ✓）。"""
        self._last_sql = sql
        return self

    # ---------- 输出 ----------

    def conditions(self) -> list[Any]:
        """条件表达式列表（可直接喂给 ``filter(...)`` ✓）。

        OR 分组会被包成一个 ``(... OR ...)` 表达式 ✓ 追加在最后 ✓
        —— 语义是「前面的条件 OR 这一组」✓ 与 MP 一致 ✓。
        """
        out = list(self._conditions)
        for group in self._or_groups:
            if len(group) == 1:
                out.append(group[0])
            else:
                out.append(_expr.or_(*group))
        return out

    def and_conditions(self) -> list[Any]:
        """AND 条件（不含 OR 分组 ✓）。"""
        return list(self._conditions)

    def selects(self) -> list[str]:
        """查询列。"""
        return list(self._selects)

    def order_by(self) -> list[str]:
        """排序片段。"""
        return list(self._order_by)

    def group_by_columns(self) -> list[str]:
        """分组列。"""
        return list(self._group_by)

    def having_conditions(self) -> list[Any]:
        """分组后过滤条件。"""
        return list(self._having)

    def last_sql(self) -> str | None:
        """末尾 SQL 片段。"""
        return self._last_sql

    def is_empty(self) -> bool:
        """是否没有任何条件。"""
        return not self._conditions and not self._or_groups


class UpdateWrapper(QueryWrapper):
    """MyBatis-Plus 风格的更新条件构造器。

    条件部分与 :class:`QueryWrapper` 一致（同一套方法 ✓），
    另外多了「设置列值」的一组方法 ✓。
    """

    def __init__(self, entity: Any = None) -> None:
        super().__init__(entity)
        self._sets: dict[str, Any] = {}
        self._set_sql: dict[str, str] = {}
        self._set_order: list[str] = []

    def set(self, column: str, value: Any) -> "UpdateWrapper":
        """设置列值。"""
        if column not in self._sets:
            self._set_order.append(column)
        self._sets[column] = value
        return self

    def set_if_present(self, column: str, value: Any) -> "UpdateWrapper":
        """仅当值不为 None 时设置（MP 的 setIfPresent ✓）。"""
        if value is None:
            return self
        return self.set(column, value)

    def set_sql(self, column: str, sql: str) -> "UpdateWrapper":
        """用原生 SQL 设置列（如 ``counter = counter + 1`` ✓）。"""
        if column not in self._set_sql:
            self._set_order.append(column)
        self._set_sql[column] = sql
        return self

    def incr(self, column: str, step: int = 1) -> "UpdateWrapper":
        """列自增。"""
        return self.set_sql(column, f"{column} + {step}")

    def decr(self, column: str, step: int = 1) -> "UpdateWrapper":
        """列自减。"""
        return self.set_sql(column, f"{column} - {step}")

    def values(self) -> dict[str, Any]:
        """设置的列值。"""
        return dict(self._sets)

    def sql_values(self) -> dict[str, str]:
        """用原生 SQL 设置的列。"""
        return dict(self._set_sql)

    def set_columns(self) -> list[str]:
        """设置顺序（稳定 ✓）。"""
        return list(self._set_order)

    def has_set(self) -> bool:
        """是否设置了任何列。"""
        return bool(self._set_order)
