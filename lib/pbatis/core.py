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
    "Transaction",
]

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
) -> bytes:
    """执行只读查询，返回 JSON bytes（对象数组，或 ``fmt="ndjson"`` 的每行一个对象）。"""
    try:
        result: bytes = _native_query_json(
            dsn, sql, params, fmt=fmt, readonly=readonly
        )
        return result
    except RuntimeError as exc:
        if not _is_duckdb(dsn, exc):
            raise
        return _duckdb_query_json(dsn, sql, params, fmt=fmt, readonly=readonly)


def execute(dsn: str, sql: str, params: Any = None) -> int:
    """单次写：临时开一条连接执行后即关，返回影响行数（DDL 给 0）。

    要复用连接、要事务，请用 ``Pool(dsn, readonly=False)``；这条函数是给
    "就跑一条 UPDATE" 的场景准备的，省掉池的簿记。
    """
    rowcount: int = _native_execute(dsn, sql, params)
    return rowcount


def query_count(
    dsn: str, sql: str, params: Any = None, *, readonly: bool = True
) -> int:
    """只返回行数；DuckDB 走同一条 Python 回退（解析一遍 JSON，别用在大结果上）。"""
    try:
        total: int = _native_query_count(dsn, sql, params, readonly=readonly)
        return total
    except RuntimeError as exc:
        if not _is_duckdb(dsn, exc):
            raise
        raw = _duckdb_query_json(dsn, sql, params, readonly=readonly)
        return len(json.loads(raw))
