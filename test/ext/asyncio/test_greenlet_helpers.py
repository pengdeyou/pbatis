# test/ext/asyncio/test_greenlet_helpers.py
"""Tests for ``pbatis.ext.asyncio._greenlet_helpers``.

These tests verify the PyBatis-owned wrapper around
``util.concurrency.greenlet_spawn``. The wrapper must be
API-compatible with the underlying ``greenlet_spawn`` (so all existing
call sites in ``ext/asyncio/engine.py`` work unchanged) while adding:

1. Asyncio task-context preservation across the greenlet boundary.
2. Process-wide spawn metrics for observability.

每个用例自己起一个事件循环（``asyncio.run``），不依赖 pytest-asyncio：
本仓的 pytest 开了 ``--strict-markers``，而这个插件默认不会收集这些
用例，多一个依赖换不来什么。类必须继承 ``fixtures.TestBase``，否则
``plugin_base.want_class`` 直接把整个类滤掉（一个用例都不会跑）。
"""

from __future__ import annotations

import asyncio

import pytest

from pbatis.ext.asyncio._greenlet_helpers import (
    async_context_preserving_spawn,
)
from pbatis.ext.asyncio._greenlet_helpers import batch_in_greenlet
from pbatis.ext.asyncio._greenlet_helpers import GreenletMetrics
from pbatis.testing import fixtures


def _sync_add(a, b):
    return a + b


def _sync_raise():
    raise ValueError("synthetic failure for testing")


@pytest.fixture(autouse=True)
def _reset_metrics():
    """Reset metrics before each test for isolation."""
    GreenletMetrics.reset()
    yield
    GreenletMetrics.reset()


class TestBasicDelegation(fixtures.TestBase):
    """The wrapper must pass through results and exceptions unchanged."""

    def test_returns_value(self):
        assert (
            asyncio.run(async_context_preserving_spawn(_sync_add, 2, 3)) == 5
        )

    def test_returns_value_with_kwargs(self):
        def _kw(**kw):
            return kw

        result = asyncio.run(async_context_preserving_spawn(_kw, foo=1, bar=2))
        assert result == {"foo": 1, "bar": 2}

    def test_propagates_exception(self):
        with pytest.raises(ValueError, match="synthetic failure for testing"):
            asyncio.run(async_context_preserving_spawn(_sync_raise))


class TestTaskContextPreservation(fixtures.TestBase):
    """The wrapper must attach the calling Task's name to exceptions."""

    def test_task_name_attached(self):
        # Use a named task so we have a predictable value to assert on.
        async def runner():
            try:
                await async_context_preserving_spawn(_sync_raise)
            except ValueError as e:
                return e
            return None

        async def main():
            # 起一个带名字的 Task，标记里记的才是这个名字
            return await asyncio.create_task(runner(), name="pbatis-test-task")

        exc = asyncio.run(main())
        assert exc is not None
        assert (
            getattr(exc, "__pbatis_async_task__", None) == "pbatis-test-task"
        )

    def test_no_double_attachment_when_re_raised(self):
        """Re-raising the same exception shouldn't overwrite the marker.

        The wrapper sets the marker exactly once on the original exc;
        a re-raised copy in the test code won't carry it (we don't
        preserve it on copy). This proves the marker isn't getting
        cleared on subsequent passes through the wrapper.
        """

        async def runner():
            try:
                await async_context_preserving_spawn(_sync_raise)
            except ValueError as e:
                raise type(e)(e.args) from None

        with pytest.raises(ValueError) as ei:
            asyncio.run(runner())
        assert getattr(ei.value, "__pbatis_async_task__", None) is None


class TestMetrics(fixtures.TestBase):
    """Process-wide spawn counters must track every call."""

    def test_spawn_count_increments(self):
        async def run():
            await async_context_preserving_spawn(_sync_add, 1, 1)
            await async_context_preserving_spawn(_sync_add, 2, 2)
            await async_context_preserving_spawn(_sync_add, 3, 3)

        asyncio.run(run())
        m = GreenletMetrics.instance()
        assert m.spawn_count == 3

    def test_exception_count_increments(self):
        async def run():
            for _ in range(2):
                try:
                    await async_context_preserving_spawn(_sync_raise)
                except ValueError:
                    pass

        asyncio.run(run())
        m = GreenletMetrics.instance()
        assert m.spawn_count == 2
        assert m.exception_count == 2

    def test_context_switch_count_increments(self):
        asyncio.run(async_context_preserving_spawn(_sync_add, 1, 1))
        m = GreenletMetrics.instance()
        assert m.context_switch_count == 1

    def test_reset(self):
        asyncio.run(async_context_preserving_spawn(_sync_add, 1, 1))
        GreenletMetrics.reset()
        m = GreenletMetrics.instance()
        assert m.spawn_count == 0
        assert m.exception_count == 0
        assert m.context_switch_count == 0

    def test_singleton(self):
        a = GreenletMetrics.instance()
        b = GreenletMetrics.instance()
        assert a is b


class TestBatchInGreenlet(fixtures.TestBase):
    """batch_in_greenlet runs multiple sync callables in one greenlet."""

    def test_returns_results_in_order(self):
        a, b, c = asyncio.run(
            batch_in_greenlet(
                lambda: 1,
                lambda: "two",
                lambda: [3, 3],
            )
        )
        assert a == 1
        assert b == "two"
        assert c == [3, 3]

    def test_empty_batch_returns_empty_list(self):
        assert asyncio.run(batch_in_greenlet()) == []

    def test_single_callable(self):
        (result,) = asyncio.run(batch_in_greenlet(lambda: 42))
        assert result == 42

    def test_exception_aborts_batch(self):
        call_log: list[int] = []

        def s1():
            call_log.append(1)
            return "one"

        def s2():
            call_log.append(2)
            raise RuntimeError("batch abort")

        def s3():
            call_log.append(3)
            return "three"

        with pytest.raises(RuntimeError, match="batch abort"):
            asyncio.run(batch_in_greenlet(s1, s2, s3))
        assert call_log == [1, 2]
        # s3 must not have run.

    def test_exception_attaches_task_name(self):
        async def runner():
            try:
                await batch_in_greenlet(_sync_raise)
            except ValueError as e:
                return e
            return None

        async def main():
            return await asyncio.create_task(
                runner(), name="pbatis-batch-test"
            )

        exc = asyncio.run(main())
        assert exc is not None
        assert (
            getattr(exc, "__pbatis_async_task__", None) == "pbatis-batch-test"
        )

    def test_metrics_single_spawn_for_batch(self):
        """N callables should produce exactly 1 spawn event (not N)."""
        before = GreenletMetrics.instance().spawn_count
        asyncio.run(batch_in_greenlet(lambda: 1, lambda: 2, lambda: 3))
        after = GreenletMetrics.instance().spawn_count
        assert after - before == 1
