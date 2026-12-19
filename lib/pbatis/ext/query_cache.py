# ext/query_cache.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""查询缓存（跨语言行为规范 B20 / B21）。

* **B20 缓存键**：必须包含 **表名**、**实体类型**、SQL 文本与参数值 ——
  同一张表可能映射到不同的实体类型，只用表名会串数据；
* **B21 写入后失效**：对表的任何写操作（插入 / 更新 / 删除）后，
  该表的**全部**缓存条目失效。

缓存按表分命名空间组织（与 gbatis 的 ``cache.NamespaceCache`` 一致），
键的构造方式同样对齐 gbatis 的 ``cache.Key``：``表名:sha256(实体类型|sql|参数)``。

用法：

.. code-block:: python

    from pbatis.ext.query_cache import QueryCache

    cache = QueryCache()
    cache.bind(session)                     # 写操作自动整表失效

    rows = cache.rows(session, select(User), entity_type=User)   # 带缓存的读
    cache.invalidate("user")               # 手工失效
"""

from __future__ import annotations

import hashlib
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Sequence

from .. import event
from .. import exc
from ..sql import Delete
from ..sql import Insert
from ..sql import Select
from ..sql import Update
from ..orm import Session

__all__ = ["QueryCache", "cache_key"]


def cache_key(table: str, entity_type: Any, sql: str, params: Sequence[Any] = ()) -> str:
    """构造缓存键：``表名:sha256(实体类型|sql|参数)``。

    :param table: 表名
    :param entity_type: 实体类型（同一张表的不同实体类型不会串数据）
    :param sql: SQL 文本
    :param params: 参数值
    """
    digest = hashlib.sha256()
    digest.update(str(entity_type).encode("utf-8"))
    digest.update(b"\x00")
    digest.update(str(sql).encode("utf-8"))
    for param in params:
        digest.update(b"\x00")
        digest.update(str(param).encode("utf-8"))
    return "%s:%s" % (table, digest.hexdigest())


class QueryCache:
    """按表分命名空间的查询缓存。"""

    def __init__(self, max_size: int = 500) -> None:
        if max_size < 0:
            raise exc.ArgumentError("缓存容量不能为负")
        self._max_size = max_size
        self._tables: Dict[str, Dict[str, Any]] = {}
        self._listeners: List[Any] = []

    # ---------- 基础操作 ----------

    @staticmethod
    def key(table: str, entity_type: Any, sql: str, params: Sequence[Any] = ()) -> str:
        """缓存键（见 :func:`cache_key`）。"""
        return cache_key(table, entity_type, sql, params)

    def get(self, key: str) -> Optional[Any]:
        """按键读取缓存值。"""
        table, _, _ = key.partition(":")
        return self._tables.get(table, {}).get(key)

    def set(self, key: str, value: Any) -> None:
        """写入缓存值。"""
        table, _, _ = key.partition(":")
        bucket = self._tables.setdefault(table, {})
        bucket[key] = value
        if 0 < self._max_size <= len(bucket):
            # 超容量：淘汰最早写入的条目
            oldest = next(iter(bucket))
            bucket.pop(oldest, None)

    def invalidate(self, table: str) -> None:
        """整表失效（B21）。"""
        self._tables.pop(table, None)

    def invalidate_all(self) -> None:
        """清空全部缓存。"""
        self._tables.clear()

    def tables(self) -> List[str]:
        """已缓存的表名。"""
        return list(self._tables)

    def __len__(self) -> int:
        return sum(len(bucket) for bucket in self._tables.values())

    # ---------- 会话集成 ----------

    def bind(self, session) -> "QueryCache":
        """绑定会话：写操作后自动整表失效（B21）。"""
        self._listeners.append(session)
        event.listen(Session, "do_orm_execute", self._on_orm_execute)
        return self

    def unbind(self) -> None:
        """解除绑定。"""
        if self._listeners:
            event.remove(Session, "do_orm_execute", self._on_orm_execute)
            self._listeners.clear()

    def _on_orm_execute(self, state) -> None:
        statement = state.statement
        if not isinstance(statement, (Insert, Update, Delete)):
            return
        table = _table_of(statement)
        if table:
            self.invalidate(table)

    # ---------- 带缓存的读 ----------

    def rows(self, session, statement, entity_type: Any = None) -> List[Any]:
        """带缓存的查询，返回结果行。

        :param session: 会话
        :param statement: 查询语句
        :param entity_type: 实体类型（参与缓存键）
        """
        table = _table_of(statement) or ""
        sql, params = _compile(statement, session)
        key = self.key(table, entity_type, sql, params)
        cached = self.get(key)
        if cached is not None:
            return list(cached)
        rows = list(session.execute(statement).all())
        self.set(key, rows)
        return rows


def _compile(statement, session) -> Any:
    """取语句的 SQL 文本与参数值（用于缓存键）。"""
    try:
        compiled = statement.compile(dialect=session.get_bind().dialect)
        return str(compiled), list(compiled.params or {})
    except Exception:  # pragma: no cover - 编译失败时退化为空文本
        return str(statement), []


def _table_of(statement) -> Optional[str]:
    """取语句涉及的表名。"""
    if isinstance(statement, Select):
        for desc in statement.column_descriptions:
            entity = desc.get("entity")
            if entity is not None:
                mapper = getattr(entity, "__mapper__", None)
                if mapper is not None:
                    return mapper.local_table.name
        for from_ in statement.froms:
            name = getattr(from_, "name", None)
            if name:
                return name
        return None
    propagate = getattr(statement, "_propagate_attrs", None)
    if propagate:
        subject = propagate.get("plugin_subject")
        if subject is not None:
            mapper = getattr(subject, "local_table", None)
            if mapper is not None:
                return mapper.name
    return None
