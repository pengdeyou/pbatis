"""SQL 语料的 ORM 对照层：用 PyBatis 表达式 / ORM API 重建同一批语句。

与 ``test_sql_corpus.py`` 的关系：

* 语料（``corpus.json``）定义「这条 SQL 应该得到什么结果」
* 本模块用 **ORM / 表达式 API** 表达同一条查询，断言

  1. 生成的 SQL 含有关键结构片段（JOIN 方式 / GROUP BY / HAVING / OVER ...）
  2. 执行结果与语料里的期望**完全一致**（复用同一份 expect，不重复写期望值）

这样既验证了 SQL 本身，也验证了 ORM 能否表达并正确执行这些写法。
"""

from __future__ import annotations

from typing import Optional

import pytest

import pbatis as sa
from pbatis import ForeignKey
from pbatis import Integer
from pbatis import Numeric
from pbatis import String
from pbatis import case
from pbatis import exists
from pbatis import func
from pbatis import select
from pbatis.orm import declarative_base
from pbatis.orm import Mapped
from pbatis.orm import mapped_column
from pbatis.orm import Session
from pbatis.testing import fixtures

from . import loader

CORPUS = loader.load_corpus()
SCHEMA = CORPUS["schema"]
SEEDS = CORPUS["seeds"]

#: 语料条目索引：ORM 用例直接复用语料的 expect / verify
BY_ID = {s["id"]: s for s in CORPUS["statements"]}
EXPECT = {s["id"]: s.get("expect", {}) for s in CORPUS["statements"]}


def _make_models():
    """与语料 schema 一一对应的 ORM 实体（每次测试一套独立 registry）。"""
    base = declarative_base()

    class Dept(base):
        __tablename__ = "t_dept"

        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        name: Mapped[str] = mapped_column(String(50), nullable=False)
        region: Mapped[Optional[str]] = mapped_column(String(50))

    class User(base):
        __tablename__ = "t_user"

        id: Mapped[int] = mapped_column(
            Integer, primary_key=True, autoincrement=True
        )
        name: Mapped[str] = mapped_column(String(50), nullable=False)
        email: Mapped[Optional[str]] = mapped_column(String(120))
        age: Mapped[Optional[int]] = mapped_column(Integer)
        dept_id: Mapped[Optional[int]] = mapped_column(
            Integer, ForeignKey("t_dept.id")
        )
        balance = mapped_column(Numeric, server_default="0")
        is_active: Mapped[int] = mapped_column(
            Integer, nullable=False, server_default="1"
        )
        created_at: Mapped[str] = mapped_column(
            String(40), server_default=sa.text("CURRENT_TIMESTAMP")
        )

    class Order(base):
        __tablename__ = "t_order"

        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        user_id: Mapped[int] = mapped_column(
            Integer, ForeignKey("t_user.id"), nullable=False
        )
        amount = mapped_column(Numeric, nullable=False)
        status: Mapped[str] = mapped_column(String(20), nullable=False)
        remark: Mapped[Optional[str]] = mapped_column(String(120))

    class OrderItem(base):
        __tablename__ = "t_order_item"

        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        order_id: Mapped[int] = mapped_column(
            Integer, ForeignKey("t_order.id"), nullable=False
        )
        product: Mapped[str] = mapped_column(String(50), nullable=False)
        qty: Mapped[int] = mapped_column(Integer, nullable=False)
        price = mapped_column(Numeric, nullable=False)

    return base, Dept, User, Order, OrderItem


@pytest.fixture()
def orm_session():
    """内存库 + ORM 会话（表结构由实体创建，数据与语料种子一致）。"""
    base, dept, user, order, item = _make_models()
    engine = sa.create_engine("sqlite://")
    base.metadata.create_all(engine)
    with engine.connect() as conn:
        for seed in SEEDS:
            conn.exec_driver_sql(seed["sql"])
        conn.commit()

    with Session(engine) as sess:
        yield sess, engine, {
            "dept": dept,
            "user": user,
            "order": order,
            "item": item,
        }


def _rows(result) -> list:
    return loader.normalize_rows(result.all())


class SqlCorpusOrmTest(fixtures.TestBase):
    """ORM 构造对照层：同样的 SQL 语义，ORM 侧必须给出同样的结果。"""

    # ---------- 基础查询 ----------

    def test_orm_projection_and_order(self, orm_session):
        """select_projection：ORM 投影 + 排序。"""
        sess, _, m = orm_session
        stmt = select(m["user"].id, m["user"].name).order_by(m["user"].id)
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["select_projection"]["rows"], "orm"
        )

    def test_orm_where_comparison(self, orm_session):
        """select_where_gt / select_where_between：比较运算。"""
        sess, _, m = orm_session
        stmt = select(m["user"].id).where(m["user"].age > 35).order_by(m["user"].id)
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["select_where_gt"]["rows"], "orm"
        )

        stmt = (
            select(m["user"].id)
            .where(m["user"].age.between(25, 35))
            .order_by(m["user"].id)
        )
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)),
            EXPECT["select_where_between"]["rows"],
            "orm",
        )

    def test_orm_where_in_and_null(self, orm_session):
        """select_where_in / select_where_is_null：IN 与 NULL 判定。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id)
            .where(m["user"].id.in_([1, 3, 5]))
            .order_by(m["user"].id)
        )
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["select_where_in_literal"]["rows"], "orm"
        )

        stmt = (
            select(m["user"].id)
            .where(m["user"].email.is_(None))
            .order_by(m["user"].id)
        )
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["select_where_is_null"]["rows"], "orm"
        )

    def test_orm_boolean_composition(self, orm_session):
        """select_where_precedence：AND 优先于 OR。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id)
            .where(
                sa.or_(
                    m["user"].dept_id == 1,
                    sa.and_(m["user"].dept_id == 2, m["user"].age > 30),
                )
            )
            .order_by(m["user"].id)
        )
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)),
            EXPECT["select_where_precedence"]["rows"],
            "orm",
        )

    def test_orm_distinct(self, orm_session):
        """select_distinct：去重投影。"""
        sess, _, m = orm_session
        stmt = select(m["user"].dept_id).distinct().order_by(m["user"].dept_id)
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["select_distinct"]["rows"], "orm"
        )

    def test_orm_limit_offset(self, orm_session):
        """select_limit_offset：分页。"""
        sess, _, m = orm_session
        stmt = select(m["user"].id).order_by(m["user"].id).limit(2).offset(2)
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)),
            EXPECT["select_limit_offset"]["rows"],
            "orm",
        )

    # ---------- JOIN ----------

    def test_orm_inner_join(self, orm_session):
        """join_inner：内连接。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id, m["user"].name, m["order"].id)
            .join(m["order"], m["order"].user_id == m["user"].id)
            .where(m["user"].id == 1)
            .order_by(m["order"].id)
        )
        sql = str(stmt.compile()).replace("\n", " ")
        assert "JOIN" in sql and "ON" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["join_inner"]["rows"], "orm"
        )

    def test_orm_left_join_group_by(self, orm_session):
        """join_left：外连接 + 分组统计。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id, func.count(m["order"].id).label("cnt"))
            .outerjoin(m["order"], m["order"].user_id == m["user"].id)
            .group_by(m["user"].id)
            .order_by(m["user"].id)
        )
        sql = str(stmt.compile()).replace("\n", " ")
        assert "LEFT OUTER JOIN" in sql, sql
        assert "GROUP BY" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["join_left"]["rows"], "orm"
        )

    def test_orm_full_outer_join(self, orm_session):
        """join_full_outer：全外连接。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id.label("uid"), m["order"].id.label("oid"))
            .outerjoin(m["order"], m["order"].user_id == m["user"].id, full=True)
            .order_by(m["user"].id, m["order"].id)
        )
        sql = str(stmt.compile()).replace("\n", " ")
        assert "FULL OUTER JOIN" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["join_full_outer"]["rows"], "orm"
        )

    # ---------- 聚合 ----------

    def test_orm_aggregate_count(self, orm_session):
        """agg_count_star / agg_count_distinct：聚合函数。"""
        sess, _, m = orm_session
        stmt = select(func.count()).select_from(m["user"])
        assert sess.execute(stmt).scalar() == EXPECT["agg_count_star"]["value"]

        stmt = select(func.count(func.distinct(m["user"].dept_id)))
        assert sess.execute(stmt).scalar() == EXPECT["agg_count_distinct"]["value"]

    def test_orm_group_by_having(self, orm_session):
        """agg_having：分组 + HAVING 过滤。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].dept_id, func.count().label("cnt"))
            .group_by(m["user"].dept_id)
            .having(func.count() > 1)
            .order_by(m["user"].dept_id)
        )
        sql = str(stmt.compile()).replace("\n", " ")
        assert "HAVING" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["agg_having"]["rows"], "orm"
        )

    # ---------- 子查询 ----------

    def test_orm_in_subquery(self, orm_session):
        """subquery_in：IN 子查询。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id)
            .where(
                m["user"].dept_id.in_(
                    select(m["dept"].id).where(m["dept"].region == "华南")
                )
            )
            .order_by(m["user"].id)
        )
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["subquery_in"]["rows"], "orm"
        )

    def test_orm_exists(self, orm_session):
        """subquery_exists：EXISTS 相关子查询。"""
        sess, _, m = orm_session
        stmt = (
            select(m["user"].id)
            .where(
                exists(
                    select(m["order"].id).where(
                        sa.and_(
                            m["order"].user_id == m["user"].id,
                            m["order"].amount > 100,
                        )
                    )
                )
            )
            .order_by(m["user"].id)
        )
        sql = str(stmt.compile()).replace("\n", " ")
        assert "EXISTS" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["subquery_exists"]["rows"], "orm"
        )

    def test_orm_scalar_subquery(self, orm_session):
        """subquery_scalar：标量子查询作为投影列。"""
        sess, _, m = orm_session
        total = (
            select(func.sum(m["order"].amount))
            .where(m["order"].user_id == m["user"].id)
            .scalar_subquery()
        )
        stmt = (
            select(m["user"].name, total.label("total"))
            .where(m["user"].id.in_([1, 3]))
            .order_by(m["user"].id)
        )
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["subquery_scalar"]["rows"], "orm"
        )

    # ---------- CTE / 窗口 / 集合运算 / 表达式 ----------

    def test_orm_cte(self, orm_session):
        """cte_simple：CTE（add_cte）。"""
        sess, _, m = orm_session
        cte = (
            select(m["user"].dept_id, func.count().label("cnt"))
            .group_by(m["user"].dept_id)
            .cte("d")
        )
        stmt = (
            select(cte.c.dept_id, cte.c.cnt)
            .where(cte.c.cnt >= 2)
            .order_by(cte.c.dept_id)
            .add_cte(cte)
        )
        sql = str(stmt.compile()).replace("\n", " ")
        assert "WITH" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["cte_simple"]["rows"], "orm"
        )

    def test_orm_window_function(self, orm_session):
        """window_row_number：窗口函数。"""
        sess, _, m = orm_session
        stmt = select(
            m["user"].id,
            func.row_number()
            .over(
                partition_by=m["user"].dept_id,
                order_by=m["user"].age.desc(),
            )
            .label("rn"),
        ).order_by(m["user"].dept_id, sa.text("rn"))
        sql = str(stmt.compile()).replace("\n", " ")
        assert "OVER (" in sql and "PARTITION BY" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["window_row_number"]["rows"], "orm"
        )

    def test_orm_union(self, orm_session):
        """setop_union：UNION 去重合并。"""
        sess, _, m = orm_session
        left = select(m["user"].dept_id).where(m["user"].id <= 2)
        right = select(m["user"].dept_id).where(m["user"].id >= 4)
        stmt = left.union(right).order_by(sa.column("dept_id"))
        sql = str(stmt.compile()).replace("\n", " ")
        assert "UNION" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)), EXPECT["setop_union"]["rows"], "orm"
        )

    def test_orm_case_expression(self, orm_session):
        """expr_case_searched：CASE WHEN。"""
        sess, _, m = orm_session
        stmt = select(
            m["user"].name,
            case(
                (m["user"].age >= 35, "senior"),
                (m["user"].age >= 25, "middle"),
                else_="junior",
            ).label("level"),
        ).order_by(m["user"].id)
        sql = str(stmt.compile()).replace("\n", " ")
        assert "CASE WHEN" in sql, sql
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)),
            EXPECT["expr_case_searched"]["rows"],
            "orm",
        )

    # ---------- 写操作 ----------

    def test_orm_update_where(self, orm_session):
        """dml_update_where：ORM 条件更新。"""
        sess, _, m = orm_session
        sess.execute(
            sa.update(m["user"]).where(m["user"].id == 1).values(age=99)
        )
        sess.commit()
        stmt = select(m["user"].age).where(m["user"].id == 1)
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)),
            BY_ID["dml_update_where"]["verify"]["expect"]["rows"],
            "orm",
        )

    def test_orm_delete_where(self, orm_session):
        """dml_delete_where：ORM 条件删除。"""
        sess, _, m = orm_session
        result = sess.execute(
            sa.delete(m["order"]).where(m["order"].status == "CANCEL")
        )
        sess.commit()
        assert (
            result.rowcount
            == BY_ID["dml_delete_where"]["expect"]["rowcount"]
        )
        stmt = select(func.count()).select_from(m["order"])
        assert (
            sess.execute(stmt).scalar()
            == BY_ID["dml_delete_where"]["verify"]["expect"]["value"]
        )

    def test_orm_bulk_insert(self, orm_session):
        """dml_insert_multi_row：ORM 批量插入。"""
        sess, _, m = orm_session
        dept = m["dept"]
        sess.execute(
            sa.insert(dept),
            [
                {"id": 11, "name": "A", "region": "东"},
                {"id": 12, "name": "B", "region": "西"},
                {"id": 13, "name": "C", "region": None},
            ],
        )
        sess.commit()
        stmt = select(dept.id).where(dept.id >= 11).order_by(dept.id)
        loader.assert_rows_equal(
            _rows(sess.execute(stmt)),
            BY_ID["dml_insert_multi_row"]["verify"]["expect"]["rows"],
            "orm",
        )
