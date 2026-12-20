"""SQL 语料 · 分片层（第四层）：用 PyBatis 自己的分片 API 表达同一批分片意图。

与其它三层的分工：

* 执行层 / 编译层 / ORM 对照层 → 验「同一条 SQL 在不同语言里行为一致」
* **分片层** → 验「同一批分片意图在��同语言里结果集合一致」

分片路由算法各语言可以不同（取模 / 哈希），所以只断言**与算法无关的不变量**
（写入总数 / 命中行数 / 广播总数 / 受影响行数 / 剩余行数 / 全局顺序 / 分页内容）。

Python 侧的分片是**独立数据库级**（每个分片一个 engine ✓），
Go / Java / PHP / Rust 是「同库多张物理表」✓ —— 模型不同但**语义必须一致** ✓。
"""

from __future__ import annotations

import json
import os
from typing import Any
from typing import Dict
from typing import List

import pytest

import pbatis as sa
from pbatis import Integer
from pbatis import String
from pbatis import delete
from pbatis import func
from pbatis import select
from pbatis import update
from pbatis.ext.horizontal_shard import ShardedSession
from pbatis.ext.horizontal_shard import SortKey
from pbatis.orm import Mapped
from pbatis.orm import declarative_base
from pbatis.orm import mapped_column
from pbatis.orm import sessionmaker
from pbatis.testing import fixtures

try:  # pragma: no cover - 兼容不同导入路径
    from pbatis.sql import operators
    from pbatis.sql import visitors as sql_visitors
except ImportError:  # pragma: no cover
    from pbatis import operators
    from pbatis import sql as sql_visitors

CORPUS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "corpus.json"
)


def load_sharding() -> Dict[str, Any]:
    """读取语料的 sharding 段 ✓。"""
    with open(CORPUS_PATH, "r", encoding="utf-8") as fp:
        corpus = json.load(fp)
    sharding = corpus.get("sharding")
    if not sharding:
        raise ValueError("语料缺少 sharding 段")
    return sharding


SHARDING = load_sharding()
CASES = {case["id"]: case for case in SHARDING["cases"]}


def _make_models(table: str):
    """按语料的表名造实体 ✓（列名以语料为准 ✓）。"""
    base = declarative_base()

    class CorpusShardUser(base):
        __tablename__ = table

        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        name: Mapped[str] = mapped_column(String)
        user_id: Mapped[int] = mapped_column(Integer)

    return base, CorpusShardUser


@pytest.fixture()
def shard_env():
    """搭分片环境：N 个独立分片库 + 分片会话 ✓。"""
    table = SHARDING["table"]
    shard_key = SHARDING["shard_key"]
    count = int(SHARDING["shard_count"])
    shards = tuple("s%d" % i for i in range(count))

    base, model = _make_models(table)
    engines: Dict[str, Any] = {}
    for name in shards:
        engine = sa.create_engine("sqlite://")
        base.metadata.create_all(engine)
        engines[name] = engine

    def shard_chooser(mapper, instance, clause=None):
        # 写路径：按分片键路由 ✓ —— **缺分片键直接报错** ✓（不许广播写入 ✓）
        if instance is None:
            return None
        key = getattr(instance, shard_key, None)
        if key is None:
            raise ValueError("缺分片键 %s：无法路由" % shard_key)
        return "s%d" % (int(key) % count)

    def identity_chooser(
        mapper,
        primary_key,
        *,
        lazy_loaded_from,
        execution_options,
        bind_arguments,
        **kw,
    ):
        # 主键查不到确定分片 → 查全部 ✓
        return list(shards)

    def execute_chooser(orm_context):
        # 查询路径：从 whereclause 解析分片键 ✓ 解析不到 → 广播全部分片 ✓
        statement = orm_context.statement
        found: List[Any] = []

        class FindShardKey(sql_visitors.ClauseVisitor):
            def visit_binary(self, binary):
                if binary.left.shares_lineage(model.user_id):
                    if binary.operator == operators.eq:
                        found.append(binary.right.value)
                    elif binary.operator == operators.in_op:
                        found.extend(binary.right.value)

        whereclause = getattr(statement, "whereclause", None)
        if whereclause is not None:
            FindShardKey().traverse(whereclause)
        if not found:
            return list(shards)
        return sorted({"s%d" % (int(v) % count) for v in found})

    factory = sessionmaker(class_=ShardedSession, autoflush=True)
    factory.configure(
        shards=engines,
        shard_chooser=shard_chooser,
        identity_chooser=identity_chooser,
        execute_chooser=execute_chooser,
    )
    sess = factory()
    try:
        yield sess, engines, model
    finally:
        sess.close()


def _seed(sess, model) -> None:
    """按语料的 rows 写入种子数据 ✓。"""
    for row in SHARDING["rows"]:
        sess.add(
            model(
                id=row["id"],
                name=row["name"],
                user_id=row["user_id"],
            )
        )
    sess.commit()


def _total(sess, model) -> int:
    """跨分片总数（广播计数后求和 ✓）。"""
    counts = sess.execute(select(func.count()).select_from(model)).scalars().all()
    return sum(int(c) for c in counts)


class SqlCorpusShardingTest(fixtures.TestBase):
    """分片语料用例 ✓（用例 id 与语料 cases 一一对应 ✓）。"""

    def test_sql_corpus_sharding_insert_all(self, shard_env):
        """写入按分片键路由，写完总数不变 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_insert_routes"]
        expect = case["expect"]

        _seed(sess, model)
        total = _total(sess, model)

        assert total == expect["inserted"], (
            "写入条数不对：期望 %d 实际 %d" % (expect["inserted"], total)
        )
        assert total == expect["total_after"], (
            "写入后总数不对：期望 %d 实际 %d" % (expect["total_after"], total)
        )

    def test_sql_corpus_sharding_insert_missing_key(self, shard_env):
        """缺分片键写入应当报错 ✓（不许默默广播 ✓）。"""
        sess, engines, model = shard_env
        case = CASES["shard_insert_missing_key"]
        assert case["expect"]["error"] is True

        sess.add(model(id=99, name="缺键", user_id=None))
        with pytest.raises(Exception):
            sess.commit()

    def test_sql_corpus_sharding_query_by_key(self, shard_env):
        """带分片键的查询只命中一个分片 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_query_hit"]
        expect = case["expect"]

        _seed(sess, model)
        key = case["key"]
        rows = sess.execute(
            select(model).where(model.user_id == key)
        ).scalars().all()

        assert len(rows) == expect["rows_with_key"], (
            "命中行数不对：期望 %d 实际 %d" % (expect["rows_with_key"], len(rows))
        )
        assert all(row.user_id == key for row in rows), "命中的行分片键不对"

    def test_sql_corpus_sharding_query_broadcast(self, shard_env):
        """不带分片键的查询广播到全部分片并合并 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_query_broadcast"]
        expect = case["expect"]

        _seed(sess, model)
        rows = sess.execute(select(model)).scalars().all()

        assert len(rows) == expect["total"], (
            "广播行数不对：期望 %d 实际 %d" % (expect["total"], len(rows))
        )

    def test_sql_corpus_sharding_count_broadcast(self, shard_env):
        """跨分片计数 = 各分片之和 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_count"]
        expect = case["expect"]

        _seed(sess, model)
        total = _total(sess, model)

        assert total == expect["total"], (
            "计数不对：期望 %d 实际 %d" % (expect["total"], total)
        )

    def test_sql_corpus_sharding_update_by_key(self, shard_env):
        """按分片键更新只影响命中的行 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_update_by_key"]
        expect = case["expect"]

        _seed(sess, model)
        key = case["key"]
        result = sess.execute(
            update(model).where(model.user_id == key).values(name="改")
        )
        sess.commit()

        assert result.rowcount == expect["affected_rows_with_key"], (
            "受影响行数不对：期望 %d 实际 %d"
            % (expect["affected_rows_with_key"], result.rowcount)
        )
        changed = sess.execute(
            select(model).where(model.name == "改")
        ).scalars().all()
        assert len(changed) == expect["affected_total"], (
            "被改的行数不对：期望 %d 实际 %d"
            % (expect["affected_total"], len(changed))
        )

    def test_sql_corpus_sharding_delete_broadcast(self, shard_env):
        """广播删除清空全部分片 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_delete_broadcast"]
        expect = case["expect"]

        _seed(sess, model)
        before = _total(sess, model)
        assert before == expect["deleted_total"], (
            "删除前总数不对：期望 %d 实际 %d"
            % (expect["deleted_total"], before)
        )

        sess.execute(delete(model))
        sess.commit()
        left = _total(sess, model)

        assert left == expect["left"], (
            "删除后应为空：期望 %d 实际 %d" % (expect["left"], left)
        )

    def test_sql_corpus_sharding_sort_asc(self, shard_env):
        """全局排序：合并后整体有序 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_global_sort"]
        expect = case["expect"]

        _seed(sess, model)
        rows = sess.execute_sorted(select(model), SortKey(column="id"))

        ids = [row.id for row in rows]
        assert ids == expect["order"], (
            "全局排序结果不对：期望 %r 实际 %r" % (expect["order"], ids)
        )

    def test_sql_corpus_sharding_page(self, shard_env):
        """全局分页：查询 → 排序 → 切片 ✓。"""
        sess, engines, model = shard_env
        case = CASES["shard_global_page"]
        expect = case["expect"]

        _seed(sess, model)
        page = sess.execute_page(
            select(model),
            SortKey(column="id"),
            page=case["page"],
            page_size=case["size"],
        )

        assert page.total == expect["total"], (
            "分页总数不对：期望 %d 实际 %d" % (expect["total"], page.total)
        )
        ids = [row.id for row in page.rows]
        assert ids == expect["ids"], (
            "分页内容不对：期望 %r 实际 %r" % (expect["ids"], ids)
        )
