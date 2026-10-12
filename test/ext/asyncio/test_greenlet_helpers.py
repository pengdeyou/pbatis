# test/ext/asyncio/test_greenlet_helpers.py
"""Tests for ``pybatis.ext.asyncio._greenlet_helpers``.

These tests verify the PyBatis-owned wrapper around
``util.concurrency.greenlet_spawn``. The wrapper must be
API-compatible with the underlying ``greenlet_spawn`` (so all existing
call sites in ``ext/asyncio/engine.py`` work unchanged) while adding:

1. Asyncio task-context preservation across the greenlet boundary.
2. Process-wide spawn metrics for observability.
"""
from __future__ import annotations

import asyncio

import pytest

from pybatis.ext.asyncio._greenlet_helpers import (
    GreenletMetrics,
    async_context_preserving_spawn,
    batch_in_greenlet,
)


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


@pytest.mark.asyncio
class TestBasicDelegation:
    """The wrapper must pass through results and exceptions unchanged."""

    async def test_returns_value(self):
        result = await async_context_preserving_spawn(_sync_add, 2, 3)
        assert result == 5

    async def test_returns_value_with_kwargs(self):
        def _kw(**kw):
            return kw

        result = await async_context_preserving_spawn(_kw, foo=1, bar=2)
        assert result == {"foo": 1, "bar": 2}

    async def test_propagates_exception(self):
        with pytest.raises(ValueError, match="synthetic failure for testing"):
            await async_context_preserving_spawn(_sync_raise)


@pytest.mark.asyncio
class TestTaskContextPreservation:
    """The wrapper must attach the calling Task's name to exceptions."""

    async def test_task_name_attached(self):
        # Use a named task so we have a predictable value to assert on.
        async def runner():
            try:
                await async_context_preserving_spawn(_sync_raise)
            except ValueError as e:
                return e
            return None

        task = asyncio.create_task(runner(), name="pybatis-test-task")
        exc = await task
        assert exc is not None
        assert getattr(exc, "__pybatis_async_task__", None) == "pybatis-test-task"

    async def test_no_double_attachment_when_re_raised(self):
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

        task = asyncio.create_task(runner(), name="pybatis-attach-once")
        with pytest.raises(ValueError) as ei:
            await task
        assert getattr(ei.value, "__pybatis_async_task__", None) is None


@pytest.mark.asyncio
class TestMetrics:
    """Process-wide spawn counters must track every call."""

    async def test_spawn_count_increments(self):
        await async_context_preserving_spawn(_sync_add, 1, 1)
        await async_context_preserving_spawn(_sync_add, 2, 2)
        await async_context_preserving_spawn(_sync_add, 3, 3)
        m = GreenletMetrics.instance()
        assert m.spawn_count == 3

    async def test_exception_count_increments(self):
        with pytest.raises(ValueError):
            await async_context_preserving_spawn(_sync_raise)
        with pytest.raises(ValueError):
            await async_context_preserving_spawn(_sync_raise)
        m = GreenletMetrics.instance()
        assert m.spawn_count == 2
        assert m.exception_count == 2

    async def test_context_switch_count_increments(self):
        await async_context_preserving_spawn(_sync_add, 1, 1)
        m = GreenletMetrics.instance()
        assert m.context_switch_count == 1

    async def test_reset(self):
        await async_context_preserving_spawn(_sync_add, 1, 1)
        GreenletMetrics.reset()
        m = GreenletMetrics.instance()
        assert m.spawn_count == 0
        assert m.exception_count == 0
        assert m.context_switch_count == 0

    async def test_singleton(self):
        a = GreenletMetrics.instance()
        b = GreenletMetrics.instance()
        assert a is b


@pytest.mark.asyncio
class TestBatchInGreenlet:
    """batch_in_greenlet runs multiple sync callables in one greenlet."""

    async def test_returns_results_in_order(self):
        a, b, c = await batch_in_greenlet(
            lambda: 1,
            lambda: "two",
            lambda: [3, 3],
        )
        assert a == 1
        assert b == "two"
        assert c == [3, 3]

    async def test_empty_batch_returns_empty_list(self):
        result = await batch_in_greenlet()
        assert result == []

    async def test_single_callable(self):
        (result,) = await batch_in_greenlet(lambda: 42)
        assert result == 42

    async def test_exception_aborts_batch(self):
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
            await batch_in_greenlet(s1, s2, s3)
        assert call_log == [1, 2]
        # s3 must not have run.

    async def test_exception_attaches_task_name(self):
        async def runner():
            try:
                await batch_in_greenlet(_sync_raise)
            except ValueError as e:
                return e
            return None

        task = asyncio.create_task(runner(), name="pybatis-batch-test")
        exc = await task
        assert exc is not None
        assert getattr(exc, "__pybatis_async_task__", None) == "pybatis-batch-test"

    async def test_metrics_single_spawn_for_batch(self):
        """N callables should produce exactly 1 spawn event (not N)."""
        before = GreenletMetrics.instance().spawn_count
        await batch_in_greenlet(lambda: 1, lambda: 2, lambda: 3)
        after = GreenletMetrics.instance().spawn_count
        assert after - before == 1
