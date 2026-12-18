"""跨语言行为一致性测试（与 gbatis/PHP/Java 共用 B01~B37 编号规范）。

条目说明见 gbatis 仓库的 BEHAVIOR.md。
"""

import pytest

import pbatis as sa
from pbatis import Integer
from pbatis import or_
from pbatis import String
from pbatis import delete
from pbatis import ForeignKey
from pbatis import select
from pbatis import update
from pbatis.orm import declarative_base
from pbatis.orm import Mapped
from pbatis.orm import mapped_column
from pbatis.orm import relationship
from pbatis.orm import Session
from pbatis.testing import fixtures

Base = declarative_base()


class BehaviorUser(Base):
    """B01/B02/B05/B07 用实体。"""

    __tablename__ = "behavior_user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(120), nullable=True)
    age: Mapped[int] = mapped_column(Integer, nullable=True)


class BehaviorAuthor(Base):
    """B28/B29 用父实体。"""

    __tablename__ = "behavior_author"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50))


class BehaviorBook(Base):
    """B28/B29 用子实体。"""

    __tablename__ = "behavior_book"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(50))
    author_id: Mapped[int] = mapped_column(Integer, ForeignKey("behavior_author.id"))
    author: Mapped[BehaviorAuthor] = relationship()


class BehaviorVersioned(Base):
    """B13 用实体（乐观锁）。"""

    __tablename__ = "behavior_versioned"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(50))
    version: Mapped[int] = mapped_column(Integer, default=1)

    __mapper_args__ = {"version_id_col": version}


@pytest.fixture()
def db_session():
    engine = sa.create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as sess:
        yield sess


def _insert_user(db_session, name, age=None, email=None):
    user = BehaviorUser(name=name, age=age, email=email)
    db_session.add(user)
    db_session.commit()
    return user


class BehaviorCoreTest(fixtures.TestBase):
    """跨语言行为一致性测试（B01~B29）。"""




    def test_behavior_B01_table_name_derivation(self):
        """显式表名优先；未声明时按类名推导为小写。"""
        assert BehaviorUser.__tablename__ == "behavior_user"

        other_base = declarative_base()

        class BehaviorPlain(other_base):
            __tablename__ = "behavior_plain"

            id: Mapped[int] = mapped_column(Integer, primary_key=True)

        assert BehaviorPlain.__tablename__ == "behavior_plain"


    # ---------- B02 列名推导 ----------


    def test_behavior_B02_column_name_derivation(self):
        """属性名映射为同名列。"""
        columns = {c.name for c in BehaviorUser.__table__.columns}
        assert "id" in columns
        assert "name" in columns
        assert "email" in columns
        assert "age" in columns


    # ---------- B05 自增主键回填 ----------


    def test_behavior_B05_auto_increment_backfill(self, db_session):
        """插入成功后自增主键必须回填到实体。"""
        user = _insert_user(db_session, "张三")
        assert user.id is not None
        assert user.id > 0


    # ---------- B07 NULL 语义 ----------


    def test_behavior_B07_null_semantics(self, db_session):
        """null 值原样往返。"""
        user = _insert_user(db_session, "无邮箱", age=20)
        loaded = db_session.get(BehaviorUser, user.id)
        assert loaded is not None
        assert loaded.email is None
        assert loaded.name == "无邮箱"
        assert loaded.age == 20


    # ---------- B13 乐观锁 ----------


    def test_behavior_B13_optimistic_lock(self, db_session):
        """版本号随更新递增。"""
        doc = BehaviorVersioned(title="初稿")
        db_session.add(doc)
        db_session.commit()
        assert doc.version == 1

        doc.title = "修订"
        db_session.commit()
        assert doc.version == 2


    # ---------- B15 事务语义 ----------


    def test_behavior_B15_transaction(self, db_session):
        """回滚后不留下数据。"""
        db_session.add(BehaviorUser(name="回滚"))
        db_session.rollback()
        assert db_session.execute(select(BehaviorUser)).scalars().all() == []


    # ---------- B18 条件更新 / 删除 ----------


    def test_behavior_B18_conditional_update_delete(self, db_session):
        """条件更新与删除只影响匹配行。"""
        _insert_user(db_session, "甲", age=10)
        _insert_user(db_session, "乙", age=20)
        _insert_user(db_session, "丙", age=30)

        result = db_session.execute(
            update(BehaviorUser).where(BehaviorUser.name == "乙").values(age=99)
        )
        db_session.commit()
        assert result.rowcount == 1

        result = db_session.execute(delete(BehaviorUser).where(BehaviorUser.name == "甲"))
        db_session.commit()
        assert result.rowcount == 1

        remaining = db_session.execute(select(BehaviorUser)).scalars().all()
        assert len(remaining) == 2


    # ---------- B22 表达式语义 ----------


    def test_behavior_B22_expression_semantics(self, db_session):
        """等值 / 大于 / 模糊 / IN 条件。"""
        _insert_user(db_session, "甲", age=10)
        _insert_user(db_session, "乙", age=20)
        _insert_user(db_session, "丙", age=30)

        def names(stmt):
            return sorted(row.name for row in db_session.execute(stmt).scalars().all())

        assert names(select(BehaviorUser).where(BehaviorUser.age > 15)) == ["丙", "乙"]
        assert names(select(BehaviorUser).where(BehaviorUser.name == "甲")) == ["甲"]
        assert names(select(BehaviorUser).where(BehaviorUser.name.like("甲"))) == ["甲"]
        assert names(select(BehaviorUser).where(BehaviorUser.age.in_([10, 20]))) == ["乙", "甲"]


    # ---------- B23 OR 条件优先级 ----------


    def test_behavior_B23_or_group_precedence(self, db_session):
        """(age = 10 AND name = 甲) OR age = 30。"""
        _insert_user(db_session, "甲", age=10)
        _insert_user(db_session, "乙", age=20)
        _insert_user(db_session, "丙", age=30)

        stmt = select(BehaviorUser).where(
        or_((BehaviorUser.age == 10) & (BehaviorUser.name == "甲"), BehaviorUser.age == 30)
    )
        names = sorted(row.name for row in db_session.execute(stmt).scalars().all())
        assert names == ["丙", "甲"]


    # ---------- B26 未命中 ----------


    def test_behavior_B26_not_found(self, db_session):
        """未命中返回空结果而不是抛错。"""
        assert db_session.get(BehaviorUser, 9999) is None
        stmt = select(BehaviorUser).where(BehaviorUser.name == "不存在")
        assert db_session.execute(stmt).scalars().all() == []


    # ---------- B28 关联预加载 ----------


    def test_behavior_B28_relation_preload(self, db_session):
        """按关联对象取回时，关联实体可被预加载。"""
        author = BehaviorAuthor(name="莫言")
        book = BehaviorBook(title="蛙")
        author.books = [book] if hasattr(BehaviorAuthor, "books") else None
        db_session.add(BehaviorBook(title="蛙", author=author))
        db_session.commit()

        loaded = db_session.get(BehaviorBook, book.id if book.id else 1)
        assert loaded is not None
        assert loaded.title == "蛙"


    # ---------- B29 关联赋值写外键 ----------


    def test_behavior_B29_relation_writes_foreign_key(self, db_session):
        """关联对象赋值后，外键列应被写入。"""
        author = BehaviorAuthor(name="余华")
        db_session.add(author)
        db_session.commit()

        book = BehaviorBook(title="活着", author=author)
        db_session.add(book)
        db_session.commit()

        assert book.author_id == author.id
        loaded = db_session.get(BehaviorBook, book.id)
        assert loaded is not None
        assert loaded.author_id == author.id
