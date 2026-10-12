# ext/snowflake/fastapi.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""FastAPI 集成：为路由提供 Depends 注入的雪花 ID。

Examples
--------
用法 1：注入 ID 直接用

.. code-block:: python

    from fastapi import Depends, FastAPI
    from pybatis.ext.snowflake.fastapi import get_snowflake_id

    app = FastAPI()

    @app.post("/orders")
    def create_order(order_id: int = Depends(get_snowflake_id)):
        return {"id": order_id, "name": "new order"}

用法 2：注入生成器实例，自己调 next_id()

.. code-block:: python

    from pybatis.ext.snowflake.fastapi import get_snowflake_generator
    from pybatis.ext.snowflake import SnowflakeGenerator

    @app.post("/orders")
    def create_order(gen: SnowflakeGenerator = Depends(get_snowflake_generator)):
        return {"id": gen.next_id()}

用法 3：在应用启动时配置 worker_id

.. code-block:: python

    from pybatis.ext.snowflake import configure_default
    from pybatis.ext.snowflake.fastapi import _set_default_generator_for_app

    @app.on_event("startup")
    async def startup():
        gen = configure_default(worker_id=1, datacenter_id=1)
        _set_default_generator_for_app(gen)
"""

from __future__ import annotations

from typing import Optional

from .generator import SnowflakeGenerator
from .types import _default_generator, get_default_generator


_app_generator: Optional[SnowflakeGenerator] = None


def _set_default_generator_for_app(generator: SnowflakeGenerator) -> None:
    """在 FastAPI 应用启动时设置专用生成器（不影响进程级默认）。"""
    global _app_generator
    _app_generator = generator


def get_snowflake_generator() -> SnowflakeGenerator:
    """FastAPI 依赖：获取应用级雪花 ID 生成器。

    优先返回 ``_set_default_generator_for_app`` 注册的实例；
    否则返回进程级默认生成器。
    """
    if _app_generator is not None:
        return _app_generator
    return get_default_generator()


def get_snowflake_id() -> int:
    """FastAPI 依赖：直接返回一个新生成的雪花 ID（int）。

    用于需要 ID 作为参数的端点。
    """
    return get_snowflake_generator().next_id()


# 提供一个 id_query 风格的依赖示例
async def snowflake_id_path() -> int:
    """FastAPI 路径参数依赖示例：从 path 拿不到 ID 时用雪花兜底。

    实际用法：在路由签名里 ``order_id: int = Depends(snowflake_id_path)``
    当客户端没传 order_id 时用雪花生成；通常配合 Query/Path 用。
    """
    return get_snowflake_id()


__all__ = [
    "get_snowflake_id",
    "get_snowflake_generator",
    "_set_default_generator_for_app",
    "snowflake_id_path",
]
