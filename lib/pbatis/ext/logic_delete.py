# ext/logic_delete.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""逻辑删除（跨语言行为规范 B10 / B11 / B12）。

声明逻辑删除列后：

* **B10**：所有针对该实体的查询 / 更新自动追加 ``列 = 未删除值`` 过滤条件；
* **B11**：删除操作转为 ``UPDATE 列 = 已删除值``（不物理删除）；
  物理删除需显式调用 :func:`hard_delete`；查询已删除记录需显式使用 :func:`with_deleted`；
* **B12**：:func:`restore` 把逻辑删除列置回未删除值。

用法：

.. code-block:: python

    from pbatis.ext.logic_delete import logic_delete, restore, hard_delete, with_deleted

    class User(Base):
        __tablename__ = "user"

        id = mapped_column(Integer, primary_key=True)
        name = mapped_column(String(50))
        deleted = mapped_column(Integer, default=0)

    logic_delete(User, "deleted")          # 声明逻辑删除列（未删除 0 / 已删除 1）

    session.add(User(name="张三"))
    session.commit()

    session.delete(user)                    # → UPDATE user SET deleted = 1
    session.commit()

    session.execute(select(User))          # 自动过滤 deleted = 0
    session.execute(with_deleted(select(User)))   # 关闭过滤，含已删除记录
    restore(session, User, 1)              # 恢复
    hard_delete(session, user)             # 物理删除
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any
from typing import Dict
from typing import Optional
from typing import Tuple

from .. import event
from .. import exc
from ..sql import Delete
from ..sql import Select
from ..sql import Update
from ..sql import and_
from ..sql import update as sa_update
from ..orm import Session

__all__ = [
    "LogicDeleteSpec",
    "logic_delete",
    "spec_of",
    "restore",
    "hard_delete",
    "with_deleted",
    "INCLUDE_DELETED_OPTION",
]


#: 关闭逻辑删除过滤的执行选项名（``with_deleted()`` 使用）。
INCLUDE_DELETED_OPTION = "pbatis_include_deleted"


@dataclass(frozen=True)
class LogicDeleteSpec:
    """逻辑删除列描述。"""

    #: 目标实体
    model: type
    #: 逻辑删除列的**属性名**
    column: str
    #: 未删除（存活）时的取值
    not_deleted: Any = 0
    #: 已删除时的取值
    deleted: Any = 1


_SPECS: Dict[type, LogicDeleteSpec] = {}
_INSTALLED = False
_LOCAL = threading.local()


def logic_delete(
    model: type,
    column: str = "deleted",
    not_deleted: Any = 0,
    deleted: Any = 1,
) -> LogicDeleteSpec:
    """声明逻辑删除列。

    :param model: 目标实体类
    :param column: 逻辑删除列的属性名
    :param not_deleted: 未删除（存活）时的取值
    :param deleted: 已删除时的取值
    """
    if model is None:
        raise exc.ArgumentError("实体不能为 None")
    if not column:
        raise exc.ArgumentError("逻辑删除列名不能为空")
    spec = LogicDeleteSpec(model, column, not_deleted, deleted)
    _SPECS[model] = spec
    _install()
    return spec


def spec_of(model: type) -> Optional[LogicDeleteSpec]:
    """取实体的逻辑删除配置；未声明返回 None。"""
    return _SPECS.get(model)


def with_deleted(statement):
    """关闭逻辑删除过滤（查询含已删除记录）。"""
    return statement.execution_options(**{INCLUDE_DELETED_OPTION: True})


def restore(session: Session, model: type, *criteria) -> int:
    """恢复（B12）：把逻辑删除列置回未删除值。

    :param session: 会话
    :param model: 目标实体类
    :param criteria: 定位条件（如 ``User.id == 1``）；为空则恢复全部记录
    :return: 受影响行数
    """
    spec = _require(model)
    statement = sa_update(model).values({spec.column: spec.not_deleted})
    if criteria:
        statement = statement.where(and_(*criteria))
    # 恢复针对的是「已删除」记录，需绕开逻辑删除过滤
    statement = statement.execution_options(**{INCLUDE_DELETED_OPTION: True})
    result = session.execute(statement)
    session.commit()
    return result.rowcount


def hard_delete(session: Session, obj) -> None:
    """物理删除（B11）：绕过逻辑删除转换，真正删除记录。"""
    _LOCAL.skip = True
    try:
        session.delete(obj)
        session.flush()
    finally:
        _LOCAL.skip = False


def _require(model: type) -> LogicDeleteSpec:
    spec = _SPECS.get(model)
    if spec is None:
        raise exc.ArgumentError(
            "实体 %s 没有声明逻辑删除列（先调用 logic_delete(...)）" % model.__name__
        )
    return spec


def _install() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True
    event.listen(Session, "do_orm_execute", _on_orm_execute)
    event.listen(Session, "before_flush", _on_before_flush)


def _on_before_flush(session, flush_context, instances) -> None:
    """ORM 刷新时：把「删除实体」转成「更新逻辑删除列」。

    <p>ORM 的 flush 删除不经过 :func:`do_orm_execute`，因此这里在删除落库前
    把对象从待删除集合里摘出来、改写逻辑删除列，再交回会话按脏数据更新。</p>
    """
    if getattr(_LOCAL, "skip", False):
        return
    for obj in list(session.deleted):
        model = type(obj)
        spec = _SPECS.get(model)
        if spec is None:
            continue
        setattr(obj, spec.column, spec.deleted)
        session.expunge(obj)
        session.add(obj)


def _on_orm_execute(state) -> None:
    """拦截 ORM 执行：加过滤条件 / 把删除转成更新。"""
    if getattr(_LOCAL, "skip", False):
        return
    statement = state.statement
    options = getattr(state, "execution_options", None) or {}
    if options.get(INCLUDE_DELETED_OPTION):
        return
    model = _model_of(statement)
    if model is None:
        return
    spec = _SPECS.get(model)
    if spec is None:
        return
    attribute = getattr(model, spec.column, None)
    if attribute is None:
        raise exc.ArgumentError(
            "逻辑删除列不存在：%s.%s" % (model.__name__, spec.column)
        )
    if isinstance(statement, Delete):
        # 逻辑删除：DELETE → UPDATE SET 列 = 已删除值
        state.statement = sa_update(model).where(statement.whereclause).values(
            {spec.column: spec.deleted}
        )
        return
    if isinstance(statement, (Select, Update)):
        # 查询 / 更新自动过滤已删除记录
        state.statement = statement.where(attribute == spec.not_deleted)


def _model_of(statement) -> Optional[type]:
    """取语句的目标实体；不是 ORM 实体语句返回 None。"""
    if isinstance(statement, Select):
        for desc in statement.column_descriptions:
            entity = desc.get("entity")
            if entity is not None:
                return entity
        return None
    # Delete / Update：ORM 实体语句带有 plugin_subject（Mapper）
    propagate = getattr(statement, "_propagate_attrs", None)
    if propagate:
        subject = propagate.get("plugin_subject")
        if subject is not None:
            return getattr(subject, "class_", None)
    return None
