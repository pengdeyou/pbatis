# ext/snowflake/async_generator.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""异步雪花 ID 生成器（asyncio.Lock 保护）。

适合多个 asyncio 协程并发请求 ID 而不冲突的场景。

Examples
--------
.. code-block:: python

    import asyncio
    from pybatis.ext.snowflake.async_generator import AsyncSnowflakeGenerator

    async def main():
        gen = AsyncSnowflakeGenerator(worker_id=1, datacenter_id=1)
        ids = await asyncio.gather(*[gen.next_id() for _ in range(100)])
        assert len(set(ids)) == 100    # 100% 唯一

    asyncio.run(main())

如果只跑一个协程，也可用 ``SnowflakeGenerator`` 同步版（更快）。
"""

from __future__ import annotations

import asyncio
import time
from typing import Optional

from .generator import ClockMovedBackwardsError, TWITTER_EPOCH, SnowflakeGenerator


class AsyncSnowflakeGenerator:
    """asyncio 版的雪花 ID 生成器。

    Parameters 与 :class:`SnowflakeGenerator` 相同（除 ``clock`` 外）。
    用 ``asyncio.Lock`` 保护内部状态；同一事件循环内多协程并发安全。
    """

    def __init__(
        self,
        worker_id: int = 0,
        datacenter_id: int = 0,
        epoch: int = TWITTER_EPOCH,
        sequence_bits: int = 12,
        worker_id_bits: int = 5,
        datacenter_id_bits: int = 5,
    ) -> None:
        # 复用同步版的所有参数校验
        self._sync = SnowflakeGenerator(
            worker_id=worker_id,
            datacenter_id=datacenter_id,
            epoch=epoch,
            sequence_bits=sequence_bits,
            worker_id_bits=worker_id_bits,
            datacenter_id_bits=datacenter_id_bits,
        )
        self._lock = asyncio.Lock()

    @property
    def worker_id(self) -> int:
        return self._sync.worker_id

    @property
    def datacenter_id(self) -> int:
        return self._sync.datacenter_id

    @property
    def epoch(self) -> int:
        return self._sync.epoch

    async def next_id(self) -> int:
        """生成下一个雪花 ID（协程安全）。"""
        async with self._lock:
            return self._sync.next_id()

    def parse(self, snowflake_id: int) -> dict:
        """解析雪花 ID（同步，无锁）。"""
        return self._sync.parse(snowflake_id)


__all__ = ["AsyncSnowflakeGenerator"]
