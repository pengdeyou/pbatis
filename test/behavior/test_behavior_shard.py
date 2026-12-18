"""跨语言行为一致性测试：分片（B31/B33/B34）。

条目说明见 gbatis 仓库的 BEHAVIOR.md。

Python 版 PyBatis 的分片是**独立数据库级**（每个分片一个 engine），
与 Go/Java 的「同库多张物理表」模型不同，但路由/广播语义必须一致。
"""

import pytest

import pbatis as sa
from pbatis import Integer
from pbatis import String
from pbatis import delete
from pbatis import select
from pbatis import update

try:  # pragma: no cover - 兼容不同导入路径
    from pbatis.sql import visitors as sql_visitors
except ImportError:  # pragma: no cover
    from pbatis import sql as sql_visitors

try:  # pragma: no cover
    from pbatis.sql import operators
except ImportError:  # pragma: no cover
    from pbatis import operators
from pbatis.ext.horizontal_shard import ShardedSession
from pbatis.ext.horizontal_shard import SortKey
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

    # ---------- B35 分片条件更新与删除 ----------

    def test_behavior_B35_shard_conditional_update(self, shard_session):
        """条件带分片键的更新只作用于命中的分片，受影响行数为命中分片之和。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        result = sess.execute(
            update(order_model)
            .where(order_model.shard_key == 1)
            .values(amount=999)
        )
        sess.commit()
        assert result.rowcount == 1, (
            "B35 只应命中 1 行，实际 %s" % result.rowcount
        )

        # 分片键 1 → s1；s0 里的数据不能被改到
        with engines["s0"].connect() as conn:
            s0_amounts = [
                row[0]
                for row in conn.execute(
                    sa.text("SELECT amount FROM behavior_shard_order ORDER BY id")
                ).all()
            ]
        with engines["s1"].connect() as conn:
            s1_amounts = [
                row[0]
                for row in conn.execute(
                    sa.text("SELECT amount FROM behavior_shard_order ORDER BY id")
                ).all()
            ]
        assert 999 not in s0_amounts, "B35 不该改动未命中的分片，实际 %s" % s0_amounts
        assert 999 in s1_amounts, "B35 命中的分片必须被更新，实际 %s" % s1_amounts

    def test_behavior_B35_shard_broadcast_update(self, shard_session):
        """条件不带分片键的更新广播到全部分片，受影响行数为各分片之和。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        result = sess.execute(
            update(order_model).where(order_model.amount > 0).values(amount=7)
        )
        sess.commit()
        # amount>0 命中 3 行（amount=0 那条不满足条件）
        assert result.rowcount == 3, (
            "B35 广播更新的受影响行数应为各分片之和 3，实际 %s" % result.rowcount
        )

        total = 0
        for engine in engines.values():
            with engine.connect() as conn:
                total += conn.execute(
                    sa.text(
                        "SELECT COUNT(*) FROM behavior_shard_order WHERE amount = 7"
                    )
                ).scalar()
        assert total == 3, "B35 广播更新应命中全部分片，实际 %s" % total

    def test_behavior_B35_shard_conditional_delete(self, shard_session):
        """条件带分片键的删除只作用于命中的分片。"""
        sess, engines, order_model = shard_session
        for i in range(4):
            sess.add(order_model(shard_key=i, amount=i * 10))
        sess.commit()

        result = sess.execute(delete(order_model).where(order_model.shard_key == 2))
        sess.commit()
        assert result.rowcount == 1, (
            "B35 删除只应命中 1 行，实际 %s" % result.rowcount
        )

        counts = {}
        for name, engine in engines.items():
            with engine.connect() as conn:
                counts[name] = conn.execute(
                    sa.text("SELECT COUNT(*) FROM behavior_shard_order")
                ).scalar()
        assert counts["s0"] == 1 and counts["s1"] == 2, (
            "B35 删除只能落在命中的分片（shard_key=2 → s0），实际 %s" % counts
        )

    # ---------- B36 跨分片全局排序 ----------

    def test_behavior_B36_shard_global_order(self, shard_session):
        """合并全部结果后必须做全局排序（分片内排序不构成全局有序）。"""
        sess, engines, order_model = shard_session
        # 故意让各分片内部有序、整体无序
        for shard_key, amount in ((0, 50), (1, 10), (2, 40), (3, 20)):
            sess.add(order_model(shard_key=shard_key, amount=amount))
        sess.commit()

        rows = sess.execute_sorted(
            select(order_model).order_by(order_model.amount),
            SortKey("amount"),
        )
        amounts = [row.amount for row in rows]
        assert amounts == [10, 20, 40, 50], (
            "B36 合并后应全局升序，实际 %s" % amounts
        )

        rows = sess.execute_sorted(
            select(order_model).order_by(order_model.amount),
            SortKey("amount", desc=True),
        )
        amounts = [row.amount for row in rows]
        assert amounts == [50, 40, 20, 10], (
            "B36 合并后应全局降序，实际 %s" % amounts
        )

    def test_behavior_B36_shard_order_by_statement(self, shard_session):
        """不显式给排序键时，取语句自身的 order_by()。"""
        sess, engines, order_model = shard_session
        for shard_key, amount in ((0, 50), (1, 10), (2, 40), (3, 20)):
            sess.add(order_model(shard_key=shard_key, amount=amount))
        sess.commit()

        rows = sess.execute_sorted(select(order_model).order_by(order_model.amount))
        assert [row.amount for row in rows] == [10, 20, 40, 50]

    # ---------- B37 跨分片分页 ----------

    def test_behavior_B37_shard_global_page(self, shard_session):
        """分页 = 跨分片查询 → 全局排序 → 统一切片。"""
        sess, engines, order_model = shard_session
        for shard_key, amount in ((0, 50), (1, 10), (2, 40), (3, 20)):
            sess.add(order_model(shard_key=shard_key, amount=amount))
        sess.commit()

        page = sess.execute_page(
            select(order_model).order_by(order_model.amount),
            SortKey("amount"),
            page=1,
            page_size=2,
        )
        assert page.total == 4, "B37 总条数应为全部匹配行数，实际 %s" % page.total
        assert [row.amount for row in page.items] == [10, 20], (
            "B37 第 1 页数据错误：%s" % [row.amount for row in page.items]
        )

        page2 = sess.execute_page(
            select(order_model).order_by(order_model.amount),
            SortKey("amount"),
            page=2,
            page_size=2,
        )
        assert page2.total == 4, "B37 总条数不随页码变化"
        assert [row.amount for row in page2.items] == [40, 50], (
            "B37 第 2 页数据错误：%s" % [row.amount for row in page2.items]
        )

        # 越界页：空页但总数不变
        page3 = sess.execute_page(
            select(order_model).order_by(order_model.amount),
            SortKey("amount"),
            page=9,
            page_size=2,
        )
        assert len(page3) == 0, "B37 越界页应为空"
        assert page3.total == 4, "B37 越界页总数不变"

    def test_behavior_B37_shard_page_not_per_shard_limit(self, shard_session):
        """分页不能是「各分片各自 LIMIT」（那样会切错数据）。"""
        sess, engines, order_model = shard_session
        for shard_key, amount in ((0, 50), (1, 10), (2, 40), (3, 20)):
            sess.add(order_model(shard_key=shard_key, amount=amount))
        sess.commit()

        # 语句自带 limit/offset 时，按**全局**解释：合并排序后取第 2、3 条
        page = sess.execute_page(
            select(order_model).order_by(order_model.amount).limit(2).offset(1)
        )
        assert [row.amount for row in page.items] == [20, 40], (
            "B37 分页不能受分片内 LIMIT 影响，实际 %s"
            % [row.amount for row in page.items]
        )
        assert page.total == 4, "B37 总条数应为全部匹配行数，实际 %s" % page.total

        # 显式 page / page_size 优先于语句自带的 offset/limit
        page2 = sess.execute_page(
            select(order_model).order_by(order_model.amount).limit(2).offset(1),
            SortKey("amount"),
            page=1,
            page_size=2,
        )
        assert [row.amount for row in page2.items] == [10, 20], (
            "B37 显式页码应优先，实际 %s" % [row.amount for row in page2.items]
        )
