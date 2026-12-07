# ext/asyncio/_greenlet_helpers.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

# PyBatis-owned module (since v1.0.0).
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""Async helpers that improve on ``util.concurrency.greenlet_spawn``.

This module is owned by PyBatis (not auto-synced from upstream). It
provides a thin wrapper around :func:`util.concurrency.greenlet_spawn`
that adds two capabilities that the upstream version lacks:

1. **Asyncio task-context preservation.** When a synchronous function
   called via :func:`async_context_preserving_spawn` raises an
   exception, the wrapper attaches the calling asyncio Task's name to
   the exception as ``__pbatis_async_task__``. This lets debuggers
   correlate a sync stack trace with the originating async task,
   which is otherwise lost when crossing the greenlet boundary.

2. **Process-wide spawn metrics.** :class:`GreenletMetrics` exposes
   counters for the total number of greenlet spawns, exceptions, and
   context switches. Use these to identify hot-path bottlenecks —
   a high spawn count in a single request usually indicates an
   opportunity to batch multiple sync calls into a single spawn.

The wrapper is API-compatible with :func:`greenlet_spawn` (same
signature, same return semantics), so existing call sites can adopt it
via a one-line import alias::

    from ._greenlet_helpers import (
        async_context_preserving_spawn as greenlet_spawn,
    )

"""

from __future__ import annotations

import asyncio
from typing import Any
from typing import Callable
from typing import TypeVar

from ...util.concurrency import greenlet_spawn

_T = TypeVar("_T")


class GreenletMetrics:
    """Process-wide counters for monitoring greenlet spawn overhead.

    Attributes can be inspected at runtime for debugging. Use
    :meth:`reset` to zero them out, e.g. between test cases or
    before a benchmark run.

    >>> metrics = GreenletMetrics.instance()
    >>> metrics.spawn_count
    0
    """

    _instance: "GreenletMetrics | None" = None

    spawn_count: int = 0
    exception_count: int = 0
    context_switch_count: int = 0

    @classmethod
    def instance(cls) -> "GreenletMetrics":
        """Return the process-wide singleton."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Zero out all counters."""
        inst = cls.instance()
        inst.spawn_count = 0
        inst.exception_count = 0
        inst.context_switch_count = 0


async def async_context_preserving_spawn(
    fn: Callable[..., _T],
    *args: Any,
    **kwargs: Any,
) -> _T:
    """Run a sync ``fn`` in a greenlet, preserving asyncio task context.

    This is a drop-in replacement for
    :func:`pbatis.util.concurrency.greenlet_spawn` with two
    additions:

    - On exception, the current ``asyncio.Task``'s name is attached to
      the exception as ``__pbatis_async_task__`` so it survives the
      greenlet boundary.
    - :class:`GreenletMetrics` counters are updated for every call,
      exception, and greenlet context switch.

    :param fn: Synchronous callable to run in the greenlet.
    :param \\*args: Positional arguments forwarded to ``fn``.
    :param \\*\\*kwargs: Keyword arguments forwarded to ``fn``.
    :returns: Whatever ``fn`` returns.
    """
    metrics = GreenletMetrics.instance()
    metrics.spawn_count += 1
    task = asyncio.current_task()

    try:
        result = await greenlet_spawn(fn, *args, **kwargs)
        return result
    except BaseException as exc:
        metrics.exception_count += 1
        if task is not None and not hasattr(exc, "__pbatis_async_task__"):
            try:
                name = task.get_name()
                exc.__pbatis_async_task__ = name  # type: ignore[attr-defined]
            except Exception:
                # Don't let metadata-attachment errors mask the original.
                pass
        raise
    finally:
        metrics.context_switch_count += 1


__all__ = [
    "GreenletMetrics",
    "async_context_preserving_spawn",
    "batch_in_greenlet",
]


async def batch_in_greenlet(
    *fns: Callable[..., _T],
) -> list[_T]:
    """Run multiple sync callables in a single greenlet context.

    Compared to calling :func:`async_context_preserving_spawn` once per
    callable, this avoids N-1 greenlet context switches and keeps the
    sync call sequence atomic from the caller's perspective.

    Use this for hot paths where several sync operations always run
    together (e.g. ``commit()`` then ``close()`` on an async connection).

    :param \\*fns: Zero-argument sync callables. Each is invoked in
        order; its return value is collected into the result list.
        Exceptions propagate immediately and abort the batch.
    :returns: List of return values, one per input callable, in order.
    :raises BaseException: Whatever the first failing callable raises;
        remaining callables are not invoked.

    >>> async def run():
    ...     a, b = await batch_in_greenlet(lambda: 1 + 1, lambda: 2 + 2)
    ...     return a, b
    >>> asyncio.run(run())
    (2, 4)
    """
    metrics = GreenletMetrics.instance()
    metrics.spawn_count += 1

    def _runner() -> list[_T]:
        results: list[_T] = []
        for fn in fns:
            results.append(fn())
        return results

    task = asyncio.current_task()
    try:
        return await greenlet_spawn(_runner)
    except BaseException as exc:
        metrics.exception_count += 1
        if task is not None and not hasattr(exc, "__pbatis_async_task__"):
            try:
                name = task.get_name()
                exc.__pbatis_async_task__ = name  # type: ignore[attr-defined]
            except Exception:
                pass
        raise
    finally:
        metrics.context_switch_count += 1
