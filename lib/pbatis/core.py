# core.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""原生快通道的入口：`pbatis.core`。

真正的实现是可选依赖 `pbatis-core`（Rust 扩展），它把「查询 → JSON bytes」
整段放在原生侧完成，不构造 Python 对象。没装扩展时导入本模块会给出明确提示，
业务侧可以用 :func:`pbatis.native` 探测后再决定是否走这条通道。

DuckDB 是个例外：从 pbatis-core 0.7.0 起它不再编进原生扩展（bundled libduckdb
会让 .so 从 7 MB 涨到 63 MB）。为了不改上层调用，这里对 `duckdb://` 做了一个
明确标注的回退——用 `duckdb` 这个 Python 包跑同一条 SQL 再 dumps，比原生通道
慢约 3 倍，也没有连接池。
"""

import base64
import datetime
import decimal
import json
import threading
from typing import Any
import uuid

try:
    from pbatis_core import dialects
    from pbatis_core import Pool
    from pbatis_core import query_count as _native_query_count
    from pbatis_core import query_json as _native_query_json
except ImportError as exc:  # pragma: no cover - 取决于是否装了扩展
    raise ImportError(
        "pbatis.core 需要原生扩展，请先安装：pip install pbatis-core"
    ) from exc

#: Arrow 输出是 pbatis-core 0.9.0 才有的，老扩展没有这个符号。
try:
    from pbatis_core import query_arrow as _native_query_arrow
    from pbatis_core import supports_arrow as _native_supports_arrow
except ImportError:  # pragma: no cover - 0.8.x
    _native_query_arrow = None
    _native_supports_arrow = None

#: 写与事务是 pbatis-core 0.8.0 才有的；老扩展只做查询，这里降级成明确报错。
try:
    from pbatis_core import Transaction
    from pbatis_core import execute as _native_execute
except ImportError:  # pragma: no cover - 0.7.x
    Transaction = None

    def _native_execute(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError(
            "写入需要 pbatis-core>=0.8.0，请升级：pip install -U pbatis-core"
        )


__all__ = [
    "query_json",
    "query_count",
    "execute",
    "dialects",
    "Pool",
    "pool_for",
    "close_pools",
    "query_arrow",
    "arrow_available",
    "supports_arrow",
    "Transaction",
]

#: 只读/只写池按 (dsn, readonly, size) 缓存。单次查询要新建连接，实测固定开销
#: 330–560us；复用池之后 1 行的查询只要 80us 上下，所以默认池化。
_POOLS: dict[tuple[str, bool, int], Any] = {}
_POOLS_LOCK = threading.Lock()
_DEFAULT_POOL_SIZE = 8


def _poolable(dsn: str) -> bool:
    """这个 dsn 能不能池化。

    内存库每次连都是新库，池化等于把上一个库「记住」，语义会变；DuckDB 走的是
    Python 回退，也没有池。
    """
    target = dsn.lstrip().lower()
    if target.startswith("duckdb:"):
        return False
    if target.startswith("sqlite:"):
        body = dsn.split(":", 1)[1].lstrip("/")
        return bool(body) and not body.startswith(":memory:")
    return True


def pool_for(
    dsn: str, *, readonly: bool = True, max_size: int = _DEFAULT_POOL_SIZE
) -> Any:
    """按 dsn 取一只复用的池（同参数返回同一个对象）。"""
    key = (dsn, readonly, max_size)
    with _POOLS_LOCK:
        pool = _POOLS.get(key)
        if pool is None:
            pool = _POOLS[key] = Pool(
                dsn, max_size=max_size, readonly=readonly
            )
        return pool


def close_pools() -> None:
    """丢掉所有缓存的池（改配置、测试收尾时用）。"""
    with _POOLS_LOCK:
        _POOLS.clear()


#: 扩展的协议版本，用于上层做兼容判断。
try:
    from pbatis_core import __protocol__ as protocol  # noqa: F401
except ImportError:  # pragma: no cover
    protocol = 0


def _duckdb_path(dsn: str) -> str:
    """`duckdb:///a/b.db` / `duckdb://a.db` / `duckdb:a.db` → 文件路径。

    规则和原生侧的 dsn 归一保持一致：`:memory:` 原样保留。
    """
    rest = dsn.split(":", 1)[1] if ":" in dsn else dsn
    body = rest[2:] if rest.startswith("//") else rest
    if not body or body == ":memory:":
        return ":memory:"
    if rest.startswith("/"):
        return "/" + body.lstrip("/")
    return body


def _duckdb_default(value: Any) -> Any:
    """duckdb 会把 DECIMAL/DATE/时间/UUID/BLOB 直接给成 Python 对象，这里对齐原生通道的文本形态。"""
    if isinstance(value, decimal.Decimal):
        # 原生通道按十进制文本写出，这里不丢精度的做法是转成 int/float 之外的字符串；
        # 但 JSON 数字不能用字符串，取 float（大数会有精度损失，接口层请自行 CAST）。
        return float(value)
    if isinstance(value, datetime.datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(value)).decode()
    raise TypeError(f"无法序列化为 JSON 的 DuckDB 值：{type(value).__name__}")


def _is_duckdb(dsn: str, exc: BaseException) -> bool:
    return dsn.lstrip().lower().startswith("duckdb:") and "duckdb" in str(exc)


def _duckdb_query_json(
    dsn: str,
    sql: str,
    params: Any = None,
    *,
    fmt: str = "json",
    readonly: bool = True,
) -> bytes:
    """DuckDB 回退：走 duckdb 这个 Python 包，输出对齐原生通道。"""
    import duckdb

    path = _duckdb_path(dsn)
    conn = duckdb.connect(path, read_only=readonly and path != ":memory:")
    try:
        cur = conn.execute(sql, params if params is not None else [])
        columns = [d[0] for d in (cur.description or [])]
        rows = cur.fetchall() if columns else []
    finally:
        conn.close()

    if fmt == "ndjson":
        return "\n".join(
            json.dumps(
                dict(zip(columns, r)),
                ensure_ascii=False,
                separators=(",", ":"),
                default=_duckdb_default,
            )
            for r in rows
        ).encode()
    return json.dumps(
        [dict(zip(columns, r)) for r in rows],
        ensure_ascii=False,
        separators=(",", ":"),
        default=_duckdb_default,
    ).encode()


def query_json(
    dsn: str,
    sql: str,
    params: Any = None,
    *,
    fmt: str = "json",
    readonly: bool = True,
    pooled: bool | None = None,
) -> bytes:
    """执行只读查询，返回 JSON bytes（对象数组，或 ``fmt="ndjson"`` 的每行一个对象）。

    默认复用同 dsn 的连接池。一次查询新建连接要多付 330–560us 的固定开销，
    池化之后 1 行的查询落在 80us 上下，是按请求查询里最值钱的一处优化。
    内存库（``:memory:``）与 DuckDB 回退不池化；要退回「一次一条连接」传
    ``pooled=False``。
    """
    if pooled is None:
        pooled = readonly and _poolable(dsn)
    if pooled:
        pooled_body: bytes = pool_for(dsn).query_json(sql, params, fmt=fmt)
        return pooled_body
    try:
        result: bytes = _native_query_json(
            dsn, sql, params, fmt=fmt, readonly=readonly
        )
        return result
    except RuntimeError as exc:
        if not _is_duckdb(dsn, exc):
            raise
        return _duckdb_query_json(dsn, sql, params, fmt=fmt, readonly=readonly)


def arrow_available() -> bool:
    """原生扩展是否支持 Arrow IPC 输出（pbatis-core 0.9.0+）。"""
    return _native_query_arrow is not None


def supports_arrow(dsn: str) -> bool:
    """这个 dsn 背后的方言能不能出 Arrow（只看能力位，不连库）。

    没有 ``supports_arrow`` 的旧扩展一律按 True 返回——那时只有 sqlite 接了，
    用它去试 sqlite 是对的，试别的方言会在查询时报错。
    """
    if _native_query_arrow is None:
        return False
    if _native_supports_arrow is None:  # pragma: no cover - 0.9.0 必有
        return True
    supported: bool = _native_supports_arrow(dsn)
    return supported


def query_arrow(
    dsn: str,
    sql: str,
    params: Any = None,
    *,
    readonly: bool = True,
    pooled: bool | None = None,
) -> bytes:
    """执行只读查询，返回 **Arrow IPC stream** 字节（含 schema）。

    给「列式直出」用：前端拿 ``tableFromIPC(await res.arrayBuffer())`` 就能
    还原成表，不再走一遍 JSON。代价是整列先攒齐，超大结果集会占内存。

    不是所有方言都接了 Arrow（目前 sqlite），其它方言会抛 ``RuntimeError``；
    调用前可以用 :func:`arrow_available` 和 :func:`dialects` 先探测。
    """
    if _native_query_arrow is None:
        raise RuntimeError(
            "Arrow 输出需要 pbatis-core>=0.9.0，请升级：pip install -U pbatis-core"
        )
    if pooled is None:
        pooled = readonly and _poolable(dsn)
    if pooled:
        native_pool = pool_for(dsn)
        arrow = getattr(native_pool, "query_arrow", None)
        if arrow is not None:
            arrow_body: bytes = arrow(sql, params)
            return arrow_body
    result: bytes = _native_query_arrow(dsn, sql, params, readonly=readonly)
    return result


def execute(
    dsn: str, sql: str, params: Any = None, *, pooled: bool | None = None
) -> int:
    """单次写（INSERT / UPDATE / DELETE / DDL），返回影响行数，DDL 给 0。

    默认走同 dsn 的读写池，省掉每次建连的开销；要成组提交请用
    ``Pool(dsn, readonly=False).transaction()``。内存库不池化，
    ``pooled=False`` 可显式退回「一次一条连接」。
    """
    if pooled is None:
        pooled = _poolable(dsn)
    if pooled:
        pooled_rowcount: int = pool_for(dsn, readonly=False).execute(
            sql, params
        )
        return pooled_rowcount
    rowcount: int = _native_execute(dsn, sql, params)
    return rowcount


def stream_json(
    dsn: str,
    sql: str,
    params: Any = None,
    *,
    fmt: str = "ndjson",
    chunk: int = 65536,
    readonly: bool = True,
) -> Any:
    """分块执行只读查询：返回一个迭代器，一次给一块 JSON bytes。

    与 :func:`query_json` 一次攒满整个结果不同，这里数据边查边给——第一个字节
    在「查完」之前就能发出去，内存只占 ``chunk`` 那么多。结果语义与
    ``query_json`` 完全一致（同样的行顺序、同样的 JSON 文本），把两块拼起来就
    等于一次性查询的输出。

    ``chunk`` 是每块的字节下限（实际一块会凑到不小于它）。返回的对象带
    ``close()``：客户端中途断开时调它，生产端下一次要发就知道该收手，连接照常
    归还——不要靠丢掉迭代器来取消，那样会一直等到下一块数据。

    需要 pbatis-core >= 0.11.0。
    """
    try:
        from pbatis_core import stream_json as _native_stream_json
    except ImportError as exc:  # pragma: no cover - 取决于扩展版本
        raise ImportError(
            "分块查询需要 pbatis-core >= 0.11.0，请升级：pip install -U pbatis-core"
        ) from exc
    return _native_stream_json(
        dsn, sql, params, fmt=fmt, chunk=chunk, readonly=readonly
    )


def query_count(
    dsn: str,
    sql: str,
    params: Any = None,
    *,
    readonly: bool = True,
    pooled: bool | None = None,
) -> int:
    """只返回行数；DuckDB 走同一条 Python 回退（解析一遍 JSON，别用在大结果上）。

    与 :func:`query_json` 一样默认走池，``pooled=False`` 退回单连接。
    """
    if pooled is None:
        pooled = readonly and _poolable(dsn)
    if pooled:
        pooled_total: int = pool_for(dsn).query_count(sql, params)
        return pooled_total
    try:
        total: int = _native_query_count(dsn, sql, params, readonly=readonly)
        return total
    except RuntimeError as exc:
        if not _is_duckdb(dsn, exc):
            raise
        raw = _duckdb_query_json(dsn, sql, params, readonly=readonly)
        return len(json.loads(raw))
