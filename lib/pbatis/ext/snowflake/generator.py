# ext/snowflake/generator.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""Twitter-style Snowflake ID generator.

Generates 64-bit unique identifiers with the following structure:

.. code-block:: text

    0 | 00000...0000000000 | 00000 | 00000 | 000000000000
    ^        41 bits         ^ 5 bits ^ 5 bits ^   12 bits
    sign    timestamp        worker  data    sequence
                              id    center

The 41-bit timestamp is milliseconds since the configured ``epoch``
(default 2010-11-04 01:42:54.657 UTC, Twitter's original epoch), giving
~69 years of range.  The 5-bit ``worker_id`` and 5-bit ``datacenter_id``
together address up to 1024 nodes per cluster.  The 12-bit sequence
resets every millisecond and is incremented on each generation within
the same millisecond, providing up to 4096 IDs/ms per node.

With a full 1024-node deployment this yields up to ~4 million IDs per
millisecond, or ~4 billion IDs per second cluster-wide.
"""

from __future__ import annotations

import threading
import time
from typing import Any
from typing import Callable
from typing import Optional

# Twitter's original Snowflake epoch: 2010-11-04 01:42:54.657 UTC
TWITTER_EPOCH = 1288834974657


class SnowflakeGenerator:
    """线程安全的 Snowflake ID 生成器。

    Parameters
    ----------
    worker_id
        工作节点 ID，0-31。同一数据中心内必须唯一。
    datacenter_id
        数据中心 ID，0-31。集群内必须唯一。
    epoch
        起始时间戳（毫秒）。默认 Twitter 原版 epoch。
    sequence_bits
        序列号位数，默认 12（每毫秒 4096 个 ID）。
    worker_id_bits
        worker_id 位数，默认 5。
    datacenter_id_bits
        datacenter_id 位数，默认 5。
    clock
        可选的 callable，签名 ``() -> int``，返回当前 Unix 毫秒时间戳。
        用于测试时注入伪时钟。默认 ``None``（用 ``time.time()``）。

    Raises
    ------
    TypeError
        任一参数类型错误（如 ``worker_id="1"`` 字符串）。
    ValueError
        参数超出合法范围（如 ``worker_id=32`` 超过 5-bit 最大值 31）。

    Examples
    --------
    >>> gen = SnowflakeGenerator(worker_id=1, datacenter_id=1)
    >>> gen.next_id()
    1537200202186752
    >>> gen.next_id() > _
    True

    测试时注入伪时钟::

        from unittest.mock import MagicMock

        gen = SnowflakeGenerator(
            worker_id=1,
            datacenter_id=1,
            clock=MagicMock(return_value=1_700_000_000_000),
        )
        gen.next_id()
    """

    def __init__(
        self,
        worker_id: int = 0,
        datacenter_id: int = 0,
        epoch: int = TWITTER_EPOCH,
        sequence_bits: int = 12,
        worker_id_bits: int = 5,
        datacenter_id_bits: int = 5,
        clock: Optional["Callable[[], int]"] = None,
    ) -> None:
        # #6 优化：早期 TypeError 边界检查（避免在位运算时才挂）
        for arg_name, arg_val in [
            ("worker_id", worker_id),
            ("datacenter_id", datacenter_id),
            ("epoch", epoch),
            ("sequence_bits", sequence_bits),
            ("worker_id_bits", worker_id_bits),
            ("datacenter_id_bits", datacenter_id_bits),
        ]:
            if not isinstance(arg_val, int) or isinstance(arg_val, bool):
                raise TypeError(
                    f"{arg_name} must be int, got "
                    f"{type(arg_val).__name__}: {arg_val!r}"
                )
        if clock is not None and not callable(clock):
            raise TypeError(
                "clock must be a callable returning int, got "
                f"{type(clock).__name__}"
            )

        if sequence_bits < 0:
            raise ValueError("sequence_bits must be non-negative")
        if worker_id_bits < 0 or datacenter_id_bits < 0:
            raise ValueError("id bit widths must be non-negative")
        if sequence_bits + worker_id_bits + datacenter_id_bits > 22:
            # 41 位时间戳 + 1 符号位 = 42，留 22 给 ID 部分
            raise ValueError(
                "sequence_bits + worker_id_bits + datacenter_id_bits "
                "must be <= 22"
            )

        max_worker = (1 << worker_id_bits) - 1
        max_datacenter = (1 << datacenter_id_bits) - 1
        if not (0 <= worker_id <= max_worker):
            raise ValueError(
                f"worker_id must be in [0, {max_worker}], got {worker_id}"
            )
        if not (0 <= datacenter_id <= max_datacenter):
            raise ValueError(
                f"datacenter_id must be in [0, {max_datacenter}], "
                f"got {datacenter_id}"
            )

        self.epoch = epoch
        self.sequence_bits = sequence_bits
        self.worker_id_bits = worker_id_bits
        self.datacenter_id_bits = datacenter_id_bits
        self.worker_id = worker_id
        self.datacenter_id = datacenter_id

        # 移位常量
        self.worker_id_shift = sequence_bits
        self.datacenter_id_shift = sequence_bits + worker_id_bits
        self.timestamp_left_shift = (
            sequence_bits + worker_id_bits + datacenter_id_bits
        )
        self.sequence_mask = (1 << sequence_bits) - 1

        self._clock = clock or _system_clock_ms
        self._last_timestamp = -1
        self._sequence = 0
        self._lock = threading.Lock()

    def next_id(self) -> int:
        """生成下一个雪花 ID（线程安全）。

        Raises
        ------
        ClockMovedBackwardsError
            当系统时钟回拨超过 5ms 时。
        """
        with self._lock:
            ts = self._current_ms()
            if ts < self._last_timestamp:
                # 时钟回拨处理：等待直到追上
                delta = self._last_timestamp - ts
                if delta > 5:
                    raise ClockMovedBackwardsError(
                        f"Clock moved backwards by {delta}ms; "
                        "refusing to generate ID"
                    )
                # 小幅回拨：自旋等待
                time.sleep((delta + 1) / 1000.0)
                ts = self._current_ms()

            if ts == self._last_timestamp:
                self._sequence = (self._sequence + 1) & self.sequence_mask
                if self._sequence == 0:
                    # 当前毫秒序列号用尽，等待下一毫秒
                    ts = self._wait_next_ms(self._last_timestamp)
            else:
                self._sequence = 0

            self._last_timestamp = ts

            return (
                ((ts - self.epoch) << self.timestamp_left_shift)
                | (self.datacenter_id << self.datacenter_id_shift)
                | (self.worker_id << self.worker_id_shift)
                | self._sequence
            )

    def parse(self, snowflake_id: int) -> dict[str, Any]:
        """解析雪花 ID，返回其组成字段。

        Returns
        -------
        dict
            包含 ``timestamp``（生成时刻的 Unix 毫秒时间戳）、
            ``datetime``（UTC datetime 对象）、
            ``datacenter_id``、``worker_id``、``sequence``。
        """
        from datetime import datetime
        from datetime import timezone

        sequence = snowflake_id & self.sequence_mask
        worker = (snowflake_id >> self.worker_id_shift) & (
            (1 << self.worker_id_bits) - 1
        )
        datacenter = (snowflake_id >> self.datacenter_id_shift) & (
            (1 << self.datacenter_id_bits) - 1
        )
        ts_ms = (snowflake_id >> self.timestamp_left_shift) + self.epoch

        return {
            "timestamp": ts_ms,
            "datetime": datetime.fromtimestamp(
                ts_ms / 1000.0, tz=timezone.utc
            ),
            "datacenter_id": datacenter,
            "worker_id": worker,
            "sequence": sequence,
        }

    def _current_ms(self) -> int:
        return self._clock()

    def _wait_next_ms(self, last_ts: int) -> int:
        ts = self._current_ms()
        while ts <= last_ts:
            ts = self._current_ms()
        return ts


class ClockMovedBackwardsError(RuntimeError):
    """系统时钟回拨超过容忍阈值时抛出。"""


def _system_clock_ms() -> int:
    """返回当前 Unix 毫秒时间戳。"""
    return int(time.time() * 1000)
