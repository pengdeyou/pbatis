# ext/asyncio/__init__.py
# Copyright (C) 2020-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""Asyncio integration for PyBatis.

The ``__all__`` list below declares the curated public surface.
Internal helpers (e.g. ``_greenlet_helpers``) are imported here for
side-effects only.
"""

from __future__ import annotations

# Curated public API.
__all__ = [
    "async_engine_from_config",
    "AsyncConnection",
    "AsyncEngine",
    "AsyncTransaction",
    "create_async_engine",
    "create_async_pool_from_url",
    "AsyncMappingResult",
    "AsyncResult",
    "AsyncScalarResult",
    "AsyncTupleResult",
    "async_scoped_session",
    "async_object_session",
    "async_session",
    "async_sessionmaker",
    "AsyncAttrs",
    "AsyncSession",
    "AsyncSessionTransaction",
    "close_all_sessions",
    # PyBatis-owned async helpers
    "GreenletMetrics",
    "async_context_preserving_spawn",
    "batch_in_greenlet",
]

from .engine import async_engine_from_config as async_engine_from_config
from .engine import AsyncConnection as AsyncConnection
from .engine import AsyncEngine as AsyncEngine
from .engine import AsyncTransaction as AsyncTransaction
from .engine import create_async_engine as create_async_engine
from .engine import create_async_pool_from_url as create_async_pool_from_url
from .result import AsyncMappingResult as AsyncMappingResult
from .result import AsyncResult as AsyncResult
from .result import AsyncScalarResult as AsyncScalarResult
from .result import AsyncTupleResult as AsyncTupleResult
from .scoping import async_scoped_session as async_scoped_session
from .session import async_object_session as async_object_session
from .session import async_session as async_session
from .session import async_sessionmaker as async_sessionmaker
from .session import AsyncAttrs as AsyncAttrs
from .session import AsyncSession as AsyncSession
from .session import AsyncSessionTransaction as AsyncSessionTransaction
from .session import close_all_sessions as close_all_sessions

# PyBatis-owned helpers (see _greenlet_helpers.py for details).  These
# are public API: the underscore prefix on the module name is just to
# mark the implementation file as internal; the symbols themselves are
# re-exported here so users can ``from pybatis.ext.asyncio import
# batch_in_greenlet`` without reaching into the private module.
from ._greenlet_helpers import (
    GreenletMetrics as GreenletMetrics,
)
from ._greenlet_helpers import (
    async_context_preserving_spawn as async_context_preserving_spawn,
)
from ._greenlet_helpers import (
    batch_in_greenlet as batch_in_greenlet,
)

from ...util import concurrency

concurrency._concurrency_shim._initialize()
del concurrency
