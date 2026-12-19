"""跨语言行为一致性测试（补齐 B03/B04/B06/B08/B10~B12/B14/B19~B21/B24/B25/B27）。

条目说明见 gbatis 仓库的 BEHAVIOR.md。

与 :mod:`test_behavior_core` 一样，实体类**在 fixture 里按需创建**（每次测试一套新的
registry 与类），避免与其它测试 teardown 时 ``clear_mappers()`` 互相清空映射。
"""

import uuid

import pytest

import pbatis as sa
from pbatis import Integer
from pbatis import String
from pbatis import delete
from pbatis import insert
from pbatis import select
from pbatis import update
from pbatis.dialects import mssql
from pbatis.dialects import mysql
from pbatis.dialects import oracle
from pbatis.dialects import postgresql
from pbatis.dialects import sqlite
from pbatis.ext.column_rules import zero_to_null
from pbatis.ext.logic_delete import hard_delete
from pbatis.ext.logic_delete import logic_delete
from pbatis.ext.logic_delete import restore
from pbatis.ext.logic_delete import with_deleted
from pbatis.ext.query_cache import QueryCache
from pbatis.ext.snowflake import SnowflakeID
from pbatis.ext.snowflake import snowflake_id
from pbatis.orm import Mapped
from pbatis.orm import Session
from pbatis.orm import declarative_base
from pbatis.orm import mapped_column
from pbatis.orm import paginate
from pbatis.testing import fixtures


@pytest.fixture()
def models():
    """每个测试一套全新的实体。"""
    base = declarative_base()
    # 同一张表的另一个实体类型：单独一个 registry（否则同一 MetaData 里不能重复定义表）
    alias_base = declarative_base()

    class BehaviorUser(base):
        __tablename__ = "bx_user"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        name: Mapped[str] = mapped_column(String(50))
        age: Mapped[int] = mapped_column(Integer, nullable=True)
        note = "不参与映射的普通属性"

    class BehaviorComposite(base):
        __tablename__ = "bx_composite"

        a: Mapped[int] = mapped_column(Integer, primary_key=True)
        b: Mapped[int] = mapped_column(Integer, primary_key=True)
        v: Mapped[str] = mapped_column(String(20))

    class BehaviorSnowflake(base):
        __tablename__ = "bx_snowflake"

        id: Mapped[int] = mapped_column(
            SnowflakeID, primary_key=True, default=snowflake_id, autoincrement=False
        )
        name: Mapped[str] = mapped_column(String(20))

    class BehaviorUnique(base):
        __tablename__ = "bx_unique"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        code: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)

    class BehaviorSoft(base):
        __tablename__ = "bx_soft"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        name: Mapped[str] = mapped_column(String(20))
        deleted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    class BehaviorSoftAlias(alias_base):
        """同一张表的另一个实体类型（缓存键必须区分实体类型）。"""

        __tablename__ = "bx_soft"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        name: Mapped[str] = mapped_column(String(20))
        deleted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    return base, BehaviorUser, BehaviorComposite, BehaviorSnowflake, BehaviorUnique, \
        BehaviorSoft, BehaviorSoftAlias


@pytest.fixture()
def db_session(models):
    """内存库 + 会话（表结构按本次测试的实体创建）。"""
    base = models[0]
    engine = sa.create_engine("sqlite://")
    base.metadata.create_all(engine)
    with Session(engine) as sess:
        yield sess


class BehaviorExtraTest(fixtures.TestBase):
    """补齐的行为条目（B03 / B04 / B06 / B08 / B10~B12 / B14 / B19~B21 / B24 / B25 / B27）。"""

    # ---------- B03 嵌入 / 继承摊平 ----------

    def test_behavior_B03_inherited_fields_flattened(self, db_session):
        """Python 等价语义：单表继承 —— 父类字段与子类字段映射到同一张表。"""
        base = declarative_base()

        class BxBase(base):
            __tablename__ = "bx_inherit"

            id: Mapped[int] = mapped_column(Integer, primary_key=True)
            tenant_id: Mapped[int] = mapped_column(Integer)

        class BxChild(BxBase):
            extra: Mapped[str | None] = mapped_column(String(20), nullable=True)

        BxBase.metadata.create_all(db_session.get_bind())

        columns = {c.name for c in BxChild.__table__.columns}
        assert columns == {"id", "tenant_id", "extra"}, "父类字段应与子类字段摊平到同一张表"
        assert BxChild.__mapper__.local_table.name == "bx_inherit"

        db_session.execute(BxBase.__table__.insert(), [{"id": 1, "tenant_id": 7}])
        db_session.execute(
            BxChild.__table__.insert(), [{"id": 2, "tenant_id": 7, "extra": "x"}]
        )
        db_session.commit()
        rows = db_session.execute(select(BxBase.__table__).order_by(BxBase.__table__.c.id)).all()
        assert len(rows) == 2, "父子共用一张表，查询应能看到全部行"

    # ---------- B04 主键（复合 / 无主键） ----------

    def test_behavior_B04_composite_primary_key(self, db_session, models):
        """复合主键：多个字段标记主键，按声明顺序拼接 WHERE。"""
        _, _, composite_model, _, _, _, _ = models
        db_session.add(composite_model(a=1, b=2, v="甲"))
        db_session.commit()

        loaded = db_session.get(composite_model, (1, 2))
        assert loaded is not None, "复合主键应能按 (a, b) 取回"
        assert loaded.v == "甲"

    def test_behavior_B04_no_primary_key_rejected(self):
        """无主键实体：主键相关操作报「没有主键」错误。"""
        base = declarative_base()

        with pytest.raises(sa.exc.ArgumentError) as excinfo:
            class BxNoKey(base):  # noqa: B903
                __tablename__ = "bx_nopk"

                v: Mapped[str] = mapped_column(String(20))

        assert "primary key" in str(excinfo.value).lower()

    # ---------- B06 非自增主键（应用层生成） ----------

    def test_behavior_B06_application_generated_key(self, db_session, models):
        """雪花 ID 等由应用生成的主键：插入时自动生成并写入。"""
        _, _, _, snowflake_model, _, _, _ = models
        doc = snowflake_model(name="甲")
        db_session.add(doc)
        db_session.commit()

        assert doc.id is not None, "应用层主键应自动生成"
        assert doc.id > 0

        other = snowflake_model(name="乙")
        db_session.add(other)
        db_session.commit()
        assert other.id != doc.id, "生成的主键应互不相同"

    # ---------- B08 忽略字段 ----------

    def test_behavior_B08_ignored_field(self, db_session, models):
        """未映射的普通属性不参与列映射（不建列、不读写）。"""
        _, user_model, _, _, _, _, _ = models
        columns = {c.name for c in user_model.__table__.columns}
        assert "note" not in columns, "未映射属性不应建列"

        user = user_model(name="甲")
        db_session.add(user)
        db_session.commit()
        assert user.note == "不参与映射的普通属性", "普通属性仍可正常读写（只是不落库）"

    # ---------- B10 / B11 / B12 逻辑删除 ----------

    def test_behavior_B10_logic_delete_filter(self, db_session, models):
        """逻辑删除列：查询自动追加「列 = 未删除值」条件。"""
        _, _, _, _, _, soft_model, _ = models
        logic_delete(soft_model, "deleted")

        db_session.add(soft_model(name="活着的"))
        db_session.add(soft_model(name="已删除的"))
        db_session.commit()
        db_session.execute(
            update(soft_model).where(soft_model.name == "已删除的").values(deleted=1)
        )
        db_session.commit()

        rows = db_session.execute(select(soft_model)).scalars().all()
        assert [r.name for r in rows] == ["活着的"], "B10 查询应自动过滤已删除记录"

    def test_behavior_B11_delete_becomes_update(self, db_session, models):
        """删除操作转为 UPDATE；物理删除需显式 API；已删除记录仍可查（需关闭过滤）。"""
        _, _, _, _, _, soft_model, _ = models
        logic_delete(soft_model, "deleted")

        user = soft_model(name="甲")
        db_session.add(user)
        db_session.commit()

        db_session.delete(user)
        db_session.commit()

        raw = db_session.execute(
            sa.text("SELECT name, deleted FROM bx_soft")
        ).all()
        assert len(raw) == 1, "B11 逻辑删除不应物理删除记录"
        assert raw[0][1] == 1, "B11 删除应把逻辑删除列置为已删除值"

        alive = db_session.execute(select(soft_model)).scalars().all()
        assert alive == [], "已删除记录默认查不到"

        with_deleted_rows = db_session.execute(
            with_deleted(select(soft_model))
        ).scalars().all()
        assert len(with_deleted_rows) == 1, "关闭过滤后应能查到已删除记录"

        hard_delete(db_session, user)
        db_session.commit()
        raw = db_session.execute(sa.text("SELECT name FROM bx_soft")).all()
        assert raw == [], "B11 物理删除 API 应真正删除记录"

    def test_behavior_B12_restore(self, db_session, models):
        """恢复：把逻辑删除列置回未删除值。"""
        _, _, _, _, _, soft_model, _ = models
        logic_delete(soft_model, "deleted")

        user = soft_model(name="甲")
        db_session.add(user)
        db_session.commit()
        user_id = user.id
        db_session.delete(user)
        db_session.commit()

        affected = restore(db_session, soft_model, soft_model.id == user_id)
        assert affected == 1, "恢复应影响 1 行"

        rows = db_session.execute(select(soft_model)).scalars().all()
        assert len(rows) == 1, "恢复后应能查到该记录"
        assert rows[0].deleted == 0, "恢复应把逻辑删除列置回未删除值"

    # ---------- B14 唯一索引与零值 ----------

    def test_behavior_B14_unique_zero_writes_null(self, db_session, models):
        """唯一索引列的零值必须写 NULL（否则多条记录互相冲突）。"""
        _, _, _, _, unique_model, _, _ = models
        zero_to_null(unique_model)

        db_session.add(unique_model(code=""))
        db_session.commit()
        db_session.add(unique_model(code=""))
        db_session.commit()

        rows = db_session.execute(select(unique_model)).scalars().all()
        assert len(rows) == 2, "B14 零值写 NULL 后，多条空串记录不应冲突"

    # ---------- B19 分页 ----------

    def test_behavior_B19_pagination(self, db_session, models):
        """total 为总行数；items 为当页数据；页码从 1 开始；非法参数回退默认值。"""
        _, user_model, _, _, _, _, _ = models
        for i in range(25):
            db_session.add(user_model(name="n%02d" % i))
        db_session.commit()

        statement = select(user_model).order_by(user_model.id)
        page = paginate(db_session, statement, page=2, page_size=10)
        assert len(page.items) == 10, "当页应有 10 条"
        assert page.total == 25, "total 是满足条件的总行数，不受分页参数影响"
        assert page.page == 2
        assert page.pages == 3

        first = paginate(db_session, statement, page=1, page_size=10)
        assert first.items[0].name == "n00"

        illegal = paginate(db_session, statement, page=0, page_size=-1)
        assert illegal.page == 1, "非法页码应回退到 1"
        assert illegal.page_size == 10, "非法页大小应回退到默认值"

    # ---------- B20 缓存键 ----------

    def test_behavior_B20_cache_key_includes_entity_type(self):
        """缓存键必须包含表名与实体类型（同一张表的不同实体类型不能串数据）。"""
        sql = "SELECT id, name FROM bx_soft WHERE id = ?"

        key_user = QueryCache.key("bx_soft", "User", sql, (1,))
        key_alias = QueryCache.key("bx_soft", "UserAlias", sql, (1,))
        key_other_param = QueryCache.key("bx_soft", "User", sql, (2,))
        key_other_sql = QueryCache.key("bx_soft", "User", sql + " LIMIT 1", (1,))
        key_same = QueryCache.key("bx_soft", "User", sql, (1,))

        assert key_user != key_alias, "实体类型不同，缓存键必须不同"
        assert key_user != key_other_param, "参数不同，缓存键必须不同"
        assert key_user != key_other_sql, "SQL 不同，缓存键必须不同"
        assert key_user == key_same, "同样输入应得到同样的缓存键"
        assert key_user.startswith("bx_soft:"), "缓存键应以表名开头"

    def test_behavior_B20_cache_hit_and_entity_isolation(self, db_session, models):
        """同一实体命中缓存；同一张表的不同实体类型不共享缓存条目。"""
        _, _, _, _, _, soft_model, alias_model = models
        cache = QueryCache()
        cache.bind(db_session)

        db_session.add(soft_model(name="甲"))
        db_session.commit()

        statement = select(soft_model)
        first = cache.rows(db_session, statement, entity_type=soft_model)
        second = cache.rows(db_session, statement, entity_type=soft_model)
        assert len(first) == 1 and len(second) == 1
        assert len(cache) == 1, "同样的查询只应占一个缓存条目"

        alias_rows = cache.rows(db_session, select(alias_model), entity_type=alias_model)
        assert len(alias_rows) == 1
        assert len(cache) == 2, "不同实体类型应各自占一个缓存条目"

    # ---------- B21 写入后缓存失效 ----------

    def test_behavior_B21_cache_invalidated_after_write(self, db_session, models):
        """对表的任何写操作后，该表的全部缓存条目失效。"""
        _, _, _, _, _, soft_model, _ = models
        cache = QueryCache()
        cache.bind(db_session)

        db_session.add(soft_model(name="甲"))
        db_session.commit()

        cache.rows(db_session, select(soft_model), entity_type=soft_model)
        assert len(cache) == 1, "查询后应有缓存条目"

        db_session.execute(update(soft_model).values(name="改过"))
        db_session.commit()
        assert len(cache) == 0, "B21 更新后该表的缓存条目应全部失效"

        cache.rows(db_session, select(soft_model), entity_type=soft_model)
        assert len(cache) == 1
        db_session.execute(delete(soft_model))
        db_session.commit()
        assert len(cache) == 0, "B21 删除后该表的缓存条目应全部失效"

    # ---------- B24 占位符风格 ----------

    def test_behavior_B24_placeholder_style(self):
        """各方言的占位符风格 + 参数顺序必须与占位符出现顺序一致。"""
        expected = {
            "sqlite": ("qmark", "?"),
            "mysql": ("format", "%s"),
            "postgresql": ("pyformat", "%("),
            "oracle": ("named", ":"),
            "mssql": ("named", ":"),
        }
        for name, (paramstyle, token) in expected.items():
            dialect = {
                "sqlite": sqlite,
                "mysql": mysql,
                "postgresql": postgresql,
                "oracle": oracle,
                "mssql": mssql,
            }[name].dialect()
            assert dialect.paramstyle == paramstyle, "%s 的参数风格应为 %s" % (name, paramstyle)

        base = declarative_base()

        class BxPh(base):
            __tablename__ = "bx_placeholder"

            id: Mapped[int] = mapped_column(Integer, primary_key=True)
            name: Mapped[str] = mapped_column(String(20))
            age: Mapped[int] = mapped_column(Integer)

        statement = select(BxPh).where(BxPh.age > 15).where(BxPh.name == "甲")

        compiled = statement.compile(dialect=sqlite.dialect())
        sql_text = str(compiled)
        assert "?" in sql_text, "SQLite 占位符为 ?"
        assert list(compiled.params) == ["age_1", "name_1"], "参数顺序必须与占位符顺序一致"
        where_text = sql_text[sql_text.index("WHERE") :]
        assert where_text.index("age") < where_text.index("name"), "条件顺序与占位符顺序一致"

        compiled = statement.compile(dialect=postgresql.dialect())
        assert "%(age_1)s" in str(compiled), "PostgreSQL 使用具名参数占位符"

        compiled = statement.compile(dialect=oracle.dialect())
        assert ":age_1" in str(compiled), "Oracle 使用具名参数占位符"

    # ---------- B25 类型转换 ----------

    def test_behavior_B25_type_conversion(self, db_session, models):
        """数据库里的字符串数字读出时转成目标类型；转换失败不静默取零值。"""
        _, user_model, _, _, _, _, _ = models
        db_session.execute(
            sa.text("INSERT INTO bx_user (id, name, age) VALUES (1, '甲', '123')")
        )
        db_session.commit()

        loaded = db_session.get(user_model, 1)
        assert loaded is not None
        assert loaded.age == 123, "字符串数字应转成整数"
        assert isinstance(loaded.age, int)

    # ---------- B27 列名大小写 ----------

    def test_behavior_B27_column_name_case_sensitive(self, db_session, models):
        """列名按元数据精确匹配（大小写敏感）；结果里未匹配的列被忽略而非报错。"""
        _, user_model, _, _, _, _, _ = models
        db_session.add(user_model(name="甲", age=10))
        db_session.commit()

        row = db_session.execute(select(user_model.__table__)).first()
        assert row is not None
        mapping = row._mapping
        assert "name" in mapping, "列名按元数据精确匹配"
        assert "NAME" not in mapping, "B27 列名匹配大小写敏感"
        assert mapping["name"] == "甲"

        # 结果里多出的未匹配列不应报错
        rows = db_session.execute(
            select(user_model, user_model.__table__.c.id.label("extra_col"))
        ).scalars().all()
        assert len(rows) == 1, "未匹配的列被忽略而不是报错"
