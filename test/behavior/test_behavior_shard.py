"""跨语言行为一致性测试：分片（B31/B33/B34）。

条目说明见 gbatis 仓库的 BEHAVIOR.md。

Python 版 PyBatis 的分片是**独立数据库级**（每个分片一个 engine），
与 Go/Java 的「同库多张物理表」模型不同，但路由/广播语义必须一致。
"""

import pytest

import pbatis as sa
from pbatis import Integer
from pbatis import String
from pbatis import select

try:  # pragma: no cover - 兼容不同导入路径
    from pbatis.sql import visitors as sql_visitors
except ImportError:  # pragma: no cover
    from pbatis import sql as sql_visitors

try:  # pragma: no cover
    from pbatis.sql import operators
except ImportError:  # pragma: no cover
    from pbatis import operators
from pbatis.ext.horizontal_shard import ShardedSession
from pbatis.orm import declarative_base
from pbatis.orm import Mapped
from pbatis.orm import mapped_column
from pbatis.orm import sessionmaker
from pbatis.testing import fixtures

SHARDS = ("s0", "s1")


def _make_models():
    base = declarative_base()

    class BehaviorShardOrder(base):
        __tablename__ = "behavior_shard_order"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        shard_key: Mapped[int] = mapped_column(Integer)
        amount: Mapped[int] = mapped_column(Integer)

    return base, BehaviorShardOrder


@pytest.fixture()
def shard_session():
    """两个独立分片库 + 分片会话。"""
    base, order_model = _make_models()
    engines = {}
    for name in SHARDS:
        engine = sa.create_engine("sqlite://")
        base.metadata.create_all(engine)
        engines[name] = engine

    def shard_chooser(mapper, instance, clause=None):
        # 写路径：按实例上的分片键决定目标分片
        if instance is not None and hasattr(instance, "shard_key"):
            return "s%d" % (instance.shard_key % len(SHARDS))
        return None

    def identity_chooser(
        mapper,
        primary_key,
        *,
        lazy_loaded_from,
        execution_options,
        bind_arguments,
        **kw,
    ):
        return list(SHARDS)

    def execute_chooser(orm_context):
        # 查询路径：从 whereclause 解析分片键；解析不到 → 广播全部分片
        statement = orm_context.statement
        found = []

        class FindShardKey(sql_visitors.ClauseVisitor):
            def visit_binary(self, binary):
                if binary.left.shares_lineage(order_model.shard_key):
                    if binary.operator == operators.eq:
                        found.append(binary.right.value)
                    elif binary.operator == operators.in_op:
                        found.extend(binary.right.value)

        whereclause = getattr(statement, "whereclause", None)
        if whereclause is not None:
            FindShardKey().traverse(whereclause)
        if not found:
            return list(SHARDS)
        return sorted({"s%d" % (int(v) % len(SHARDS)) for v in found})

    factory = sessionmaker(class_=ShardedSession, autoflush=True)
    factory.configure(
        shards=engines,
        shard_chooser=shard_chooser,
        identity_chooser=identity_chooser,
        execute_chooser=execute_chooser,
    )
    with factory() as sess:
        yield sess, engines, order_model


class BehaviorShardTest(fixtures.TestBase):
    """分片行为测试。"""

    # ---------- B31 分片写入路由 ----------

    def test_behavior_B31_shard_write_routing(self, shard_session):
        """按分片键路由：每条记录只落到目标分片。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        counts = {}
        for name, engine in engines.items():
            with engine.connect() as conn:
                counts[name] = conn.execute(
                    sa.text("SELECT COUNT(*) FROM behavior_shard_order")
                ).scalar()
        assert sum(counts.values()) == 4, "B31 4 条记录应全部落库，实际 %s" % counts
        assert counts["s0"] == 2 and counts["s1"] == 2, "B31 应按分片键均匀落库，实际 %s" % counts

    # ---------- B33 分片广播查询 ----------

    def test_behavior_B33_shard_broadcast_query(self, shard_session):
        """不带分片键的查询应广播到全部分片并合并结果。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        rows = sess.execute(select(order_model)).scalars().all()
        assert len(rows) == 4, "B33 广播查询应合并全部分片的结果，实际 %d" % len(rows)

    # ---------- B34 分片计数 ----------

    def test_behavior_B34_shard_count(self, shard_session):
        """跨分片计数应为各分片之和。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        total = 0
        for engine in engines.values():
            with engine.connect() as conn:
                total += conn.execute(
                    sa.text("SELECT COUNT(*) FROM behavior_shard_order")
                ).scalar()
        assert total == 4, "B34 计数应为各分片之和，实际 %d" % total

    # ---------- B32 分片查询命中 ----------

    def test_behavior_B32_shard_query_hit(self, shard_session):
        """带分片键的查询只应返回命中的分片数据。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        rows = sess.execute(
            select(order_model).where(order_model.shard_key == 2)
        ).scalars().all()
        assert len(rows) == 1, "B32 带分片键的查询只应命中一个分片，实际 %d 条" % len(rows)
        assert rows[0].shard_key == 2
