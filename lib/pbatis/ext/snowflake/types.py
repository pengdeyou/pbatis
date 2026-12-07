# ext/snowflake/types.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""SnowflakeID TypeDecorator + Column type for PyBatis.

把 SnowflakeID 用作 ``Column`` 或 ``mapped_column`` 的类型，
ORM/INSERT 之前会自动调用生成器填充主键。
"""

from __future__ import annotations

from typing import Any
from typing import Optional

from pbatis import BigInteger
from pbatis import TypeDecorator
from .generator import SnowflakeGenerator
from .generator import TWITTER_EPOCH

_default_generator = SnowflakeGenerator()


def get_default_generator() -> SnowflakeGenerator:
    """获取当前进程默认的 SnowflakeGenerator。

    进程启动后第一次调用 ``snowflake_id()`` 时会惰性初始化。
    """
    return _default_generator


def set_default_generator(generator: SnowflakeGenerator) -> None:
    """替换进程默认的 SnowflakeGenerator。

    通常在应用启动时根据 ``PBATIS_SNOWFLAKE_WORKER_ID`` 等环境变量
    调用一次，让进程内所有未指定 ``generator=`` 的主键使用同一实例。
    """
    global _default_generator
    _default_generator = generator


def configure_default(
    worker_id: int = 0,
    datacenter_id: int = 0,
    epoch: int = TWITTER_EPOCH,
) -> SnowflakeGenerator:
    """用关键字参数配置进程默认生成器并返回。"""
    gen = SnowflakeGenerator(
        worker_id=worker_id,
        datacenter_id=datacenter_id,
        epoch=epoch,
    )
    set_default_generator(gen)
    return gen


def snowflake_id() -> int:
    """便捷函数：用进程默认生成器生成下一个 ID。"""
    return _default_generator.next_id()


class SnowflakeID(TypeDecorator[int]):
    """雪花 ID 的 Column 类型。

    用作主键列时，INSERT 之前会自动调用生成器填充。

    Examples
    --------
    用 Core API::

        from pbatis import Table, Column, MetaData
        from pbatis.ext.snowflake import SnowflakeID

        users = Table(
            "users",
            MetaData(),
            Column("id", SnowflakeID, primary_key=True),
            Column("name", String),
        )

    用 ORM::

        from pbatis.orm import Base, Mapped, mapped_column
        from pbatis.ext.snowflake import SnowflakeID


        class User(Base):
            __tablename__ = "users"
            id: Mapped[int] = mapped_column(SnowflakeID, primary_key=True)
            name: Mapped[str]

    Parameters
    ----------
    generator
        自定义生成器。默认使用进程级默认生成器。
    """

    impl = BigInteger
    cache_ok = True

    def __init__(
        self,
        *args: Any,
        generator: Optional[SnowflakeGenerator] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.generator = generator  # 留到 process_bind_param 时再解析默认

    @property
    def _gen(self) -> SnowflakeGenerator:
        return self.generator or _default_generator

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        """绑定参数时：如果 value 为 None，自动生成一个 ID。"""
        if value is None:
            return self._gen.next_id()
        return value

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        """读取时直接返回 int（也可包装为 SnowflakeIDWrapper 对象）。"""
        return value

    def _cached_gen_id(self) -> int:
        """供 ``Column(default=)`` 场景直接调用的快速方法。"""
        return self._gen.next_id()


def snowflake_column(*args: Any, **kwargs: Any) -> Any:
    """快捷方式：返回 ``Column(..., SnowflakeID, default=snowflake_id)`` 等价物。

    Examples
    --------
    >>> from pbatis import Table, Column, MetaData, String
    >>> from pbatis.ext.snowflake import snowflake_column
    >>> t = Table(
    ...     "users",
    ...     MetaData(),
    ...     snowflake_column("id", primary_key=True),
    ...     Column("name", String(50)),
    ... )
    """
    from pbatis import Column

    kwargs.setdefault("primary_key", True)
    if "default" not in kwargs and "server_default" not in kwargs:
        kwargs["default"] = snowflake_id
    # 第一个位置参数约定为列名 "id"，紧跟类型 SnowflakeID
    return Column(*args, SnowflakeID, **kwargs)  # type: ignore[arg-type]
