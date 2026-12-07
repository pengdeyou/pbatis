# ext/snowflake/__init__.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""Snowflake ID 分布式主键支持。

为 ``Column`` / ``mapped_column`` 提供雪花 ID 类型的字段，
在 INSERT 之前自动生成 64 位趋势递增的唯一 ID。

快速使用：

.. code-block:: python

    from pbatis import Table, Column, MetaData, String
    from pbatis.ext.snowflake import SnowflakeID

    users = Table("users", MetaData(),
        Column("id", SnowflakeID, primary_key=True),
        Column("name", String(50)),
    )

ORM 用法：

.. code-block:: python

    from pbatis.orm import Base, Mapped, mapped_column
    from pbatis.ext.snowflake import SnowflakeID

    class User(Base):
        __tablename__ = "users"
        id: Mapped[int] = mapped_column(SnowflakeID, primary_key=True)
        name: Mapped[str]

直接生成：

.. code-block:: python

    from pbatis.ext.snowflake import snowflake_id, SnowflakeGenerator

    # 进程默认生成器
    uid = snowflake_id()       # 例如 1537200202186752

    # 自定义生成器
    gen = SnowflakeGenerator(worker_id=2, datacenter_id=1)
    uid = gen.next_id()

    # 解析 ID
    info = gen.parse(uid)
    info["datetime"]   # 生成时刻（UTC）
    info["worker_id"]  # 节点 ID
    info["sequence"]   # 序列号
"""

from __future__ import annotations

from .generator import ClockMovedBackwardsError
from .generator import SnowflakeGenerator
from .generator import TWITTER_EPOCH
from .types import configure_default
from .types import get_default_generator
from .types import set_default_generator
from .types import snowflake_column
from .types import snowflake_id
from .types import SnowflakeID

# 异步生成器（asyncio.Lock 版）
try:
    from .async_generator import AsyncSnowflakeGenerator
except ImportError:  # asyncio not available
    AsyncSnowflakeGenerator = None  # type: ignore[assignment,misc]

# FastAPI 集成（按需 import，避免硬依赖 fastapi）
try:
    from . import fastapi as _fastapi
except ImportError:  # fastapi not installed
    _fastapi = None  # type: ignore[assignment]

__all__ = [
    # Generator
    "SnowflakeGenerator",
    "AsyncSnowflakeGenerator",
    "TWITTER_EPOCH",
    "ClockMovedBackwardsError",
    # Type / helpers
    "SnowflakeID",
    "snowflake_id",
    "snowflake_column",
    "configure_default",
    "get_default_generator",
    "set_default_generator",
]
