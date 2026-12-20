"""跨语言 Wrapper 语料对照（Python 侧）。

语料本体在 gbatis 仓库的 wrapper_corpus/corpus.json ✓（家族共用同一份 ✓），
本文件是它的副本 ✓（md5 一致 ✓）。

断言的是**结构**（条件条数 + 参数 + 顺序 ✓）——
SQL 文本各语言渲染不同（引号 / 占位符 ✓）所以不断言 SQL 串 ✓。
"""

from __future__ import annotations

import json
from pathlib import Path

from pbatis import column
from pbatis.ext.wrapper import QueryWrapper, UpdateWrapper
from pbatis.testing import fixtures

CORPUS = Path(__file__).parent / "corpus.json"


def _build_one(op: dict):
    col = column(op["column"])
    value = op.get("value")
    kind = op["op"]
    if kind == "eq":
        return col == value
    if kind == "ne":
        return col != value
    if kind == "gt":
        return col > value
    if kind == "ge":
        return col >= value
    if kind == "lt":
        return col < value
    if kind == "le":
        return col <= value
    if kind == "like":
        return col.like(str(value))
    if kind == "like_left":
        return col.like("%" + str(value))
    if kind == "like_right":
        return col.like(str(value) + "%")
    if kind == "not_like":
        return col.not_like(str(value))
    if kind == "in":
        return col.in_(value)
    if kind == "not_in":
        return col.not_in(value)
    if kind == "between":
        return col.between(value[0], value[1])
    if kind == "is_null":
        return col.is_(None)
    if kind == "is_not_null":
        return col.is_not(None)
    raise AssertionError(f"未知操作：{kind}")


def _build(ops: list[dict]) -> list:
    out: list = []
    for op in ops:
        kind = op["op"]
        if kind == "and":
            out.extend(_build(op["conditions"]))
        elif kind == "or":
            group = _build(op["conditions"])
            out.append(group[0] if len(group) == 1 else group)
        elif kind == "not":
            out.append(_build([op["condition"]])[0])
        else:
            out.append(_build_one(op))
    return out


def _leaf_count(condition) -> int:
    """数一个条件里的叶子谓词数（组算它里面的叶子 ✓）。

    pbatis 是 SQLAlchemy 的分支 ✓ 所以按它的类型判断 ✓：
    - ``clause_expr`` 是 AND / OR 组 ✓ → 递归数里面的叶子 ✓
    - ``NOT`` 包住的条件 ✓ → 递归 ✓
    """
    # AND / OR 组 ✓（pbatis 的 or_() 产出 BooleanClauseList ✓）
    clauses = getattr(condition, "clauses", None)
    if clauses is not None:
        return sum(_leaf_count(c) for c in clauses)
    # NOT 包装 ✓（pbatis 的 not_() 产出 UnaryExpression ✓）
    inner = getattr(condition, "element", None)
    if inner is not None and type(inner).__name__ == "UnaryExpression":
        return _leaf_count(inner.element)
    return 1


def _params(conditions: list) -> list:
    """取出编译后的参数 ✓（按编译顺序 ✓）。"""
    if not conditions:
        return []
    params: list = []
    for condition in conditions:
        compiled = condition.compile()
        for value in compiled.params.values():
            # IN 的参数是**展开**的 ✓（一个 list ✓）→ 摊平 ✓
            if isinstance(value, (list, tuple)):
                params.extend(value)
            else:
                params.append(value)
    return params


class WrapperCorpusTest(fixtures.TestBase):
    """语料对照。"""

    def _cases(self) -> list[dict]:
        doc = json.loads(CORPUS.read_text(encoding="utf-8"))
        cases = doc["cases"]
        assert cases, "语料为空"
        return cases

    def test_query_cases(self) -> None:
        for case in self._cases():
            if case.get("kind", "query") != "query":
                continue
            w = QueryWrapper()
            for op in case.get("ops", []):
                kind = op["op"]
                if kind == "and":
                    for sub in op["conditions"]:
                        w.and_(_build_one(sub))
                elif kind == "or":
                    group = _build(op["conditions"])
                    if len(group) == 1:
                        w.or_(group[0])
                    else:
                        w.or_(*group)
                elif kind == "not":
                    w.not_(_build_one(op["condition"]))
                else:
                    one = _build_one(op)
                    if kind == "eq":
                        w.eq(op["column"], op["value"])
                    elif kind == "ne":
                        w.ne(op["column"], op["value"])
                    elif kind == "gt":
                        w.gt(op["column"], op["value"])
                    elif kind == "ge":
                        w.ge(op["column"], op["value"])
                    elif kind == "lt":
                        w.lt(op["column"], op["value"])
                    elif kind == "le":
                        w.le(op["column"], op["value"])
                    elif kind == "like":
                        w.like(op["column"], str(op["value"]))
                    elif kind == "like_left":
                        w.like_left(op["column"], str(op["value"]))
                    elif kind == "like_right":
                        w.like_right(op["column"], str(op["value"]))
                    elif kind == "not_like":
                        w.not_like(op["column"], str(op["value"]))
                    elif kind == "in":
                        w.in_(op["column"], op["value"])
                    elif kind == "not_in":
                        w.not_in(op["column"], op["value"])
                    elif kind == "between":
                        w.between(op["column"], op["value"][0], op["value"][1])
                    elif kind == "is_null":
                        w.is_null(op["column"])
                    elif kind == "is_not_null":
                        w.is_not_null(op["column"])
                    else:
                        raise AssertionError(f"未知操作：{kind}")

            conditions = w.conditions()
            # **叶子谓词数** ✓（嵌套方式无关 ✓ 各语言一定相同 ✓）
            leaves = sum(_leaf_count(c) for c in conditions)
            assert leaves == case["expect"]["leaf_count"], (
                f"{case['id']} 叶子谓词数不对：{leaves}"
            )

            expected = case["expect"]["params"]
            actual = _params(conditions)
            assert len(actual) == len(expected), f"{case['id']} 参数个数不对：{actual}"
            for got, want in zip(actual, expected):
                if isinstance(want, float) and want == int(want):
                    want = int(want)
                assert got == want, f"{case['id']} 参数不对：{actual} vs {expected}"

    def test_update_cases(self) -> None:
        for case in self._cases():
            if case.get("kind") != "update":
                continue
            w = UpdateWrapper()
            for s in case.get("sets", []):
                kind = s["op"]
                if kind == "set":
                    w.set(s["column"], s["value"])
                elif kind == "set_if_present":
                    w.set_if_present(s["column"], s["value"])
                elif kind == "set_if_present_null":
                    w.set_if_present(s["column"], None)
                elif kind == "incr":
                    w.incr(s["column"], int(s["value"]))
                elif kind == "decr":
                    w.decr(s["column"], int(s["value"]))
                elif kind == "set_sql":
                    w.set_sql(s["column"], str(s["value"]))
            actual = len(w.values()) + len(w.sql_values())
            assert actual == case["expect"]["set_count"], f"{case['id']} 设置列数不对"
