"""MyBatis-Plus 风格 Wrapper 的行为测试（Python 侧）。

规范见 gbatis 仓库的 ``WRAPPER.md``（家族共用同一份 ✓）。
"""

from __future__ import annotations

from pbatis import column
from pbatis.ext.wrapper import QueryWrapper
from pbatis.ext.wrapper import UpdateWrapper
from pbatis.testing import fixtures


def _sql(conditions: list) -> str:
    """把条件编译成 SQL 片段（字面量绑定 ✓ 便于断言 ✓）。"""
    if not conditions:
        return ""
    parts = []
    for condition in conditions:
        compiled = condition.compile(compile_kwargs={"literal_binds": True})
        parts.append(str(compiled))
    return " AND ".join(parts)


class WrapperTest(fixtures.TestBase):
    """Wrapper 的行为测试。"""

    def test_comparison_conditions(self) -> None:
        w = (
            QueryWrapper()
            .eq("status", 1)
            .ne("kind", 2)
            .gt("age", 18)
            .ge("score", 60)
            .lt("age", 60)
            .le("level", 3)
        )
        sql = _sql(w.conditions())
        assert "status = 1" in sql
        assert "kind != 2" in sql
        assert "age > 18" in sql
        assert "score >= 60" in sql
        assert "level <= 3" in sql

    def test_like_variants(self) -> None:
        w = (
            QueryWrapper()
            .like("name", "张%")
            .like_left("email", "a")
            .like_right("code", "Z")
            .not_like("x", "y")
        )
        sql = _sql(w.conditions())
        assert sql.count("LIKE") == 4, sql
        assert "NOT LIKE" in sql

    def test_in_and_between(self) -> None:
        w = (
            QueryWrapper()
            .in_("id", [1, 2, 3])
            .not_in("kind", [9])
            .between("created", 1, 9)
        )
        sql = _sql(w.conditions())
        assert "IN (1, 2, 3)" in sql
        assert "NOT IN" in sql
        assert "BETWEEN 1 AND 9" in sql

    def test_null_conditions(self) -> None:
        w = QueryWrapper().is_null("deleted_at").is_not_null("updated_at")
        sql = _sql(w.conditions())
        assert "IS NULL" in sql
        assert "IS NOT NULL" in sql

    def test_or_group_semantics(self) -> None:
        w = QueryWrapper().eq("status", 1)
        w.or_(column("name") == "张三", column("name") == "李四")
        sql = _sql(w.conditions())
        assert " OR " in sql
        # 两个条件之间只有 1 个 OR ✓
        assert sql.count(" OR ") == 1, sql

    def test_projection_and_ordering(self) -> None:
        w = (
            QueryWrapper()
            .select("id", "name")
            .group_by("dept")
            .order_by_asc("created_at")
            .order_by_desc("id")
            .page(3, 20)
        )
        assert w.selects() == ["id", "name"]
        assert w.group_by_columns() == ["dept"]
        assert w.order_by() == ["created_at ASC", "id DESC"]
        assert w._limit == 20
        assert w._offset == 40

    def test_empty_wrapper(self) -> None:
        w = QueryWrapper()
        assert w.is_empty()
        w.eq("a", 1)
        assert not w.is_empty()

    def test_update_wrapper_sets(self) -> None:
        w = (
            UpdateWrapper()
            .set("status", 2)
            .set_if_present("remark", None)
            .set_if_present("tag", "x")
            .incr("score", 1)
            .decr("stock", 2)
        )
        assert w.has_set()
        assert set(w.values()) == {"status", "tag"}
        assert w.sql_values() == {"score": "score + 1", "stock": "stock - 2"}
        # 条件部分与查询构造器同一套 ✓
        w = w.eq("id", 7)
        assert "id = 7" in _sql(w.conditions())
