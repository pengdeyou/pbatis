"""SQL 语料测试：执行层（SQLite 真实跑通）+ 编译层（各方言渲染）。

执行层
    每条语句在独立的内存 SQLite 库上执行，按语料声明断言行数 / 行内容 / 标量值，
    并可选用 ``verify`` 复查语句对数据的影响。

编译层
    同一批语句用 SQLite / MySQL / PostgreSQL / Oracle / SQL Server 方言渲染，
    验证参数样式转换与方言语法不报错；``expect_contains`` 声明必须出现的片段。

语料本体：``corpus.json``（语言无关，可被 Java / PHP / Go 侧复用）。
"""

from __future__ import annotations

import pytest

import pbatis as sa
from pbatis.testing import fixtures

from . import loader

CORPUS = loader.load_corpus()
STATEMENTS = CORPUS["statements"]
SCHEMA = CORPUS["schema"]
SEEDS = CORPUS["seeds"]
SEED_BY_ID = {seed["id"]: seed for seed in SEEDS}

#: 只有这两类方言会在 SQLite 上真实执行，其余走编译层
EXECUTABLE_DIALECTS = ("portable", "sqlite")

EXECUTABLE = [s for s in STATEMENTS if s["dialect"] in EXECUTABLE_DIALECTS]
DIALECT_ONLY = [s for s in STATEMENTS if s["dialect"] not in EXECUTABLE_DIALECTS]


def _make_engine():
    return sa.create_engine("sqlite://")


def _apply_schema(conn) -> None:
    for stmt in SCHEMA:
        conn.exec_driver_sql(stmt)


def _apply_seeds(conn, seed_ids) -> None:
    for seed_id in seed_ids:
        conn.exec_driver_sql(SEED_BY_ID[seed_id]["sql"])


def _seed_ids_for(spec):
    """语料可指定要灌哪些 seed；默认全部。"""
    if "seeds" in spec:
        return list(spec["seeds"])
    return [seed["id"] for seed in SEEDS]


def _split_script(sql: str):
    """按分号切分多语句脚本（语料中的脚本不含字符串内分号）。"""
    return [part.strip() for part in sql.split(";") if part.strip()]


def _run_verify(conn, spec) -> None:
    """执行语句后复查数据影响。"""
    verify = spec.get("verify")
    if not verify:
        return
    for extra in verify.get("setup", []):
        conn.exec_driver_sql(extra)
    stmt = loader.build_statement(verify)
    result = conn.execute(stmt)
    expect = verify.get("expect", {})
    mode = verify.get("exec", "rows")
    if mode == "scalar":
        loader.assert_scalar_equal(
            result.scalar(), expect.get("value"), "verify[%s]" % spec["id"]
        )
    elif mode == "execute":
        if "rowcount" in expect:
            assert result.rowcount == expect["rowcount"], (
                "verify[%s]：受影响行数不符，期望 %d 实际 %d"
                % (spec["id"], expect["rowcount"], result.rowcount)
            )
    else:
        loader.assert_rows_equal(
            result.fetchall(), expect.get("rows", []), "verify[%s]" % spec["id"]
        )


def _exec_statement(conn, spec) -> None:
    """按语料声明的执行方式执行语句。"""
    mode = spec.get("exec", "execute")
    params = spec.get("params")

    if mode == "script":
        for part in _split_script(spec["sql"]):
            conn.exec_driver_sql(part)
        return

    if mode == "driver":
        # 位置参数：PyBatis 的 execute() 只接受 dict，位置参数走裸驱动路径
        result = conn.exec_driver_sql(spec["sql"], tuple(params or ()))
        expect = spec.get("expect", {})
        if mode == "scalar" or spec.get("expect_kind") == "scalar":
            loader.assert_scalar_equal(
                result.scalar(), expect.get("value"), spec["id"]
            )
        else:
            loader.assert_rows_equal(
                result.fetchall(), expect.get("rows", []), spec["id"]
            )
        return

    stmt = loader.build_statement(spec)

    if mode == "executemany":
        conn.execute(stmt, params)
        return

    # 表达式 API 构造的语句在执行期传参
    runtime_params = params if "expr" in spec else None
    result = conn.execute(stmt, runtime_params)

    expect = spec.get("expect", {})
    if mode == "rows":
        rows = result.fetchall()
        if "rowcount" in expect:
            # SELECT 的 rowcount 在 SQLite 上恒为 -1，这里按返回行数断言
            assert len(rows) == expect["rowcount"], (
                "%s：行数不符，期望 %d 实际 %d" % (spec["id"], expect["rowcount"], len(rows))
            )
        loader.assert_rows_equal(rows, expect.get("rows", []), spec["id"])
    elif mode == "scalar":
        loader.assert_scalar_equal(
            result.scalar(), expect.get("value"), spec["id"]
        )
    else:  # execute
        if "rowcount" in expect:
            assert result.rowcount == expect["rowcount"], (
                "%s：受影响行数不符，期望 %d 实际 %d"
                % (spec["id"], expect["rowcount"], result.rowcount)
            )


class SqlCorpusTest(fixtures.TestBase):
    """SQL 语料执行层：语句在 SQLite 上真实跑通并断言结果。"""

    @pytest.mark.parametrize(
        "spec", EXECUTABLE, ids=[s["id"] for s in EXECUTABLE]
    )
    def test_sql_statement_executes(self, spec):
        engine = _make_engine()
        try:
            with engine.connect() as conn:
                _apply_schema(conn)
                _apply_seeds(conn, _seed_ids_for(spec))
                conn.commit()

                if spec.get("exec") == "script":
                    # 事务脚本需要独占连接：种子数据的事务已在此前 commit 结束
                    for part in _split_script(spec["sql"]):
                        conn.exec_driver_sql(part)
                    conn.commit()
                else:
                    _exec_statement(conn, spec)

                _run_verify(conn, spec)
        finally:
            engine.dispose()

    @pytest.mark.parametrize(
        "spec", STATEMENTS, ids=[s["id"] for s in STATEMENTS]
    )
    def test_sql_statement_compiles_for_dialect(self, spec):
        """同一句 SQL 在目标方言下必须能渲染出合法语句。"""
        dialect = loader.dialect_for(
            "sqlite" if spec["dialect"] == "portable" else spec["dialect"]
        )
        stmt = loader.build_statement(spec)
        compiled = str(stmt.compile(dialect=dialect))
        assert compiled.strip(), "%s：编译结果为空" % spec["id"]
        for fragment in spec.get("expect_contains", []):
            assert fragment in compiled, (
                "%s：编译结果缺少片段 %r，实际=%s" % (spec["id"], fragment, compiled)
            )

    @pytest.mark.parametrize(
        "spec", DIALECT_ONLY, ids=[s["id"] for s in DIALECT_ONLY]
    )
    def test_sql_statement_dialect_specific_is_not_executable_here(self, spec):
        """方言专属语句只做编译校验，不在 SQLite 上执行。"""
        assert spec["dialect"] in loader.DIALECTS
