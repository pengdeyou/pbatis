"""SQL 语料加载与工具。

语料本体在 ``corpus.json``（语言无关），本模块只负责：

* 读取 / 校验语料结构
* 把方言名映射到 PyBatis 的方言实现
* 构造可执行语句（命名参数、位置参数、expanding 列表参数）
* 结果归一化与比较（含浮点容差）
"""

from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

import pbatis as sa
from pbatis import bindparam

__all__ = [
    "CORPUS_PATH",
    "DIALECTS",
    "load_corpus",
    "build_statement",
    "normalize_rows",
    "assert_rows_equal",
    "assert_scalar_equal",
    "dialect_for",
]

CORPUS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus.json")

#: 语料里出现过的方言名 → PyBatis 方言模块
DIALECTS = ("sqlite", "mysql", "postgresql", "oracle", "mssql")


def load_corpus(path: Optional[str] = None) -> Dict[str, Any]:
    """读取语料 JSON，并做最小结构校验。"""
    with open(path or CORPUS_PATH, "r", encoding="utf-8") as fp:
        corpus = json.load(fp)

    for key in ("schema", "seeds", "statements"):
        if key not in corpus:
            raise ValueError("语料缺少顶层字段：%s" % key)

    seen = set()
    for stmt in corpus["statements"]:
        for key in ("id", "category", "title", "dialect"):
            if key not in stmt:
                raise ValueError("语句缺少字段 %s：%r" % (key, stmt.get("id")))
        if "sql" not in stmt and "expr" not in stmt:
            raise ValueError(
                "语句必须给出 sql 或 expr：%r" % (stmt.get("id"),)
            )
        if stmt["id"] in seen:
            raise ValueError("语句 id 重复：%s" % stmt["id"])
        seen.add(stmt["id"])
        if stmt["dialect"] not in DIALECTS + ("portable",):
            raise ValueError(
                "未知方言 %s（语句 %s）" % (stmt["dialect"], stmt["id"])
            )

    seed_ids = {seed["id"] for seed in corpus["seeds"]}
    for stmt in corpus["statements"]:
        for seed_id in stmt.get("seeds", []):
            if seed_id not in seed_ids:
                raise ValueError(
                    "语句 %s 引用了不存在的 seed：%s" % (stmt["id"], seed_id)
                )

    return corpus


def dialect_for(name: str):
    """按方言名取 PyBatis 方言对象。"""
    if name == "sqlite":
        from pbatis.dialects import sqlite as mod
    elif name == "mysql":
        from pbatis.dialects import mysql as mod
    elif name == "postgresql":
        from pbatis.dialects import postgresql as mod
    elif name == "oracle":
        from pbatis.dialects import oracle as mod
    elif name == "mssql":
        from pbatis.dialects import mssql as mod
    else:
        raise ValueError("未知方言：%s" % name)
    return mod.dialect()


def build_statement(spec: Dict[str, Any]):
    """按语料定义构造可执行语句。

    - ``params`` 是 dict → 命名参数（``:name`` 占位符）
    - ``params`` 是 list → 位置参数（``?`` 占位符）
    - ``bindparams`` 里标记 ``expanding`` 的参数 → 列表展开（``IN :ids``）
    - ``expr`` → 由表达式 API 构造（text() 不支持 expanding 列表参数）
    """
    if "expr" in spec:
        return _build_expr_statement(spec["expr"])

    sql = spec["sql"]
    params = spec.get("params")

    stmt = sa.text(sql)

    expanding_names = {
        bp["name"] for bp in spec.get("bindparams", []) if bp.get("expanding")
    }

    if isinstance(params, dict):
        if expanding_names:
            # expanding 参数必须带上实际值（IN :ids）
            stmt = stmt.bindparams(
                **{
                    name: bindparam(
                        name, expanding=True, value=params.get(name)
                    )
                    for name in expanding_names
                }
            )
        stmt = stmt.bindparams(
            **{
                key: value
                for key, value in params.items()
                if key not in expanding_names
            }
        )
    elif isinstance(params, list):
        pass  # 位置参数，走 exec_driver_sql 执行
    elif params is not None:
        raise ValueError("params 必须是 dict 或 list：%r" % (params,))

    return stmt


def _build_expr_statement(expr: Dict[str, Any]):
    """用表达式 API 构造语句。

    目前支持 ``in_expanding``：``col.in_(bindparam(name, expanding=True))``。
    text() 里的 ``IN :ids`` 不会被展开，必须走这条路径。
    """
    kind = expr.get("kind")
    if kind != "in_expanding":
        raise ValueError("未知的 expr kind：%r" % kind)

    table = sa.table(expr["table"], sa.column(expr["column"], sa.Integer))
    column = table.c[expr["column"]]
    return sa.select(column).where(
        column.in_(bindparam(expr["param"], expanding=True))
    )


def normalize_rows(rows: Any) -> List[Tuple[Any, ...]]:
    """把结果行统一成 tuple 序列，便于比较。"""
    out: List[Tuple[Any, ...]] = []
    for row in rows:
        if isinstance(row, tuple):
            out.append(row)
        elif isinstance(row, list):
            out.append(tuple(row))
        elif hasattr(row, "_mapping"):
            # SQLAlchemy Row：可迭代出各列
            out.append(tuple(row))
        else:
            out.append((row,))
    return out


def _assert_value_equal(actual: Any, expected: Any, ctx: str) -> None:
    if isinstance(actual, Decimal) and isinstance(expected, (int, float)):
        # NUMERIC 列在部分方言下返回 Decimal，按数值比较
        actual = float(actual)
    if isinstance(expected, float) and isinstance(actual, (int, float)):
        assert abs(float(actual) - expected) <= max(1e-9, abs(expected) * 1e-9), (
            "%s：期望 %r，实际 %r" % (ctx, expected, actual)
        )
    else:
        assert actual == expected, "%s：期望 %r，实际 %r" % (ctx, expected, actual)


def assert_rows_equal(actual: Any, expected: Any, ctx: str = "") -> None:
    """比较结果集（浮点按容差比较）。"""
    actual_rows = normalize_rows(actual)
    expected_rows = [tuple(r) if isinstance(r, list) else (r,) for r in expected]
    assert len(actual_rows) == len(expected_rows), (
        "%s：行数不符，期望 %d 实际 %d（实际=%r）"
        % (ctx, len(expected_rows), len(actual_rows), actual_rows)
    )
    for idx, (a_row, e_row) in enumerate(zip(actual_rows, expected_rows)):
        assert len(a_row) == len(e_row), (
            "%s：第 %d 行列数不符，期望 %d 实际 %d" % (ctx, idx, len(e_row), len(a_row))
        )
        for col, (a_val, e_val) in enumerate(zip(a_row, e_row)):
            _assert_value_equal(a_val, e_val, "%s 第 %d 行第 %d 列" % (ctx, idx, col))


def assert_scalar_equal(actual: Any, expected: Any, ctx: str = "") -> None:
    """比较标量结果。"""
    _assert_value_equal(actual, expected, ctx)
