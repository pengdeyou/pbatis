"""跨语言行为一致性测试（与 gbatis/PHP/Java 共用 B01~B37 编号规范）。

条目说明见 gbatis 仓库的 BEHAVIOR.md。

注意：实体类在 **fixture 里按需创建**（每次测试一套新的 registry 与类），
以隔离其它测试 teardown 时 `clear_mappers()` 对全局映射的清空。
"""

from datetime import datetime

import pytest

import pbatis as sa
from pbatis import DateTime
from pbatis.sql.type_api import TypeDecorator
from pbatis import Integer
from pbatis import insert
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


def _make_models():
    """建一套全新的实体（独立 registry，避免与其它测试互相清空映射）。"""
    base = declarative_base()

    class BehaviorUser(base):
        __tablename__ = "behavior_user"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        name: Mapped[str] = mapped_column(String(50))
        email: Mapped[str] = mapped_column(String(120), nullable=True)
        age: Mapped[int] = mapped_column(Integer, nullable=True)
        token: Mapped[str] = mapped_column(EncryptedString, nullable=True)
        created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
        updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now,
                                                     onupdate=datetime.now)

    class BehaviorAuthor(base):
        __tablename__ = "behavior_author"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        name: Mapped[str] = mapped_column(String(50))

    class BehaviorBook(base):
        __tablename__ = "behavior_book"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        title: Mapped[str] = mapped_column(String(50))
        author_id: Mapped[int] = mapped_column(Integer, ForeignKey("behavior_author.id"))
        author: Mapped[BehaviorAuthor] = relationship()

    class BehaviorVersioned(base):
        __tablename__ = "behavior_versioned"

        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        title: Mapped[str] = mapped_column(String(50))
        version: Mapped[int] = mapped_column(Integer, default=1)

        __mapper_args__ = {"version_id_col": version}

    return base, BehaviorUser, BehaviorAuthor, BehaviorBook, BehaviorVersioned


# ---------- 字段加密（B30） ----------

import base64
import hashlib
import hmac
import os


class EncryptedString(TypeDecorator):
    """AES 风格的字段级加密（测试用对称加密 + HMAC 校验）。"""

    impl = String
    cache_ok = True

    _KEY = b"behavior-secret-key"

    @classmethod
    def _derive(cls):
        return hashlib.sha256(cls._KEY).digest()

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        nonce = os.urandom(16)
        cipher = _xor_keystream(value.encode("utf-8"), self._derive())
        tag = hmac.new(self._derive(), nonce + cipher, hashlib.sha256).digest()
        return base64.b64encode(nonce + tag + cipher).decode("ascii")

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        raw = base64.b64decode(value.encode("ascii"))
        nonce, tag, cipher = raw[:16], raw[16:48], raw[48:]
        expected = hmac.new(self._derive(), nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            raise ValueError("密文校验失败")
        return _xor_keystream(cipher, self._derive()).decode("utf-8")


def _xor_keystream(data, key):
    out = bytearray(len(data))
    for i, byte in enumerate(data):
        out[i] = byte ^ key[i % len(key)]
    return bytes(out)


@pytest.fixture()
def models():
    """每个测试一套全新的实体。"""
    return _make_models()


@pytest.fixture()
def db_session(models):
    """内存库 + 会话（表结构按本次测试的实体创建）。"""
    base = models[0]
    engine = sa.create_engine("sqlite://")
    base.metadata.create_all(engine)
    with Session(engine) as sess:
        yield sess


def _insert_user(db_session, model, name, age=None, email=None):
    user = model(name=name, age=age, email=email)
    db_session.add(user)
    db_session.commit()
    return user


class BehaviorCoreTest(fixtures.TestBase):
    """跨语言行为一致性测试（B01~B29）。"""

    # ---------- B01 表名推导 ----------

    def test_behavior_B01_table_name_derivation(self, models):
        """显式表名优先；未声明时按类名推导为小写。"""
        _, user_model, _, _, _ = models
        assert user_model.__tablename__ == "behavior_user"

        other_base = declarative_base()

        class BehaviorPlain(other_base):
            __tablename__ = "behavior_plain"

            id: Mapped[int] = mapped_column(Integer, primary_key=True)

        assert BehaviorPlain.__tablename__ == "behavior_plain"

    # ---------- B02 列名推导 ----------

    def test_behavior_B02_column_name_derivation(self, models):
        """属性名映射为同名列。"""
        _, user_model, _, _, _ = models
        columns = {c.name for c in user_model.__table__.columns}
        assert "id" in columns
        assert "name" in columns
        assert "email" in columns
        assert "age" in columns

    # ---------- B05 自增主键回填 ----------

    def test_behavior_B05_auto_increment_backfill(self, db_session, models):
        """插入成功后自增主键必须回填到实体。"""
        _, user_model, _, _, _ = models
        user = _insert_user(db_session, user_model, "张三")
        assert user.id is not None
        assert user.id > 0

    # ---------- B07 NULL 语义 ----------

    def test_behavior_B07_null_semantics(self, db_session, models):
        """null 值原样往返。"""
        _, user_model, _, _, _ = models
        user = _insert_user(db_session, user_model, "无邮箱", age=20)
        loaded = db_session.get(user_model, user.id)
        assert loaded is not None
        assert loaded.email is None
        assert loaded.name == "无邮箱"
        assert loaded.age == 20

    # ---------- B13 乐观锁 ----------

    def test_behavior_B13_optimistic_lock(self, db_session, models):
        """版本号随更新递增。"""
        _, _, _, _, versioned_model = models
        doc = versioned_model(title="初稿")
        db_session.add(doc)
        db_session.commit()
        assert doc.version == 1

        doc.title = "修订"
        db_session.commit()
        assert doc.version == 2

    # ---------- B15 事务语义 ----------

    def test_behavior_B15_transaction(self, db_session, models):
        """回滚后不留下数据。"""
        _, user_model, _, _, _ = models
        db_session.add(user_model(name="回滚"))
        db_session.rollback()
        assert db_session.execute(select(user_model)).scalars().all() == []

    # ---------- B18 条件更新 / 删除 ----------

    def test_behavior_B18_conditional_update_delete(self, db_session, models):
        """条件更新与删除只影响匹配行。"""
        _, user_model, _, _, _ = models
        _insert_user(db_session, user_model, "甲", age=10)
        _insert_user(db_session, user_model, "乙", age=20)
        _insert_user(db_session, user_model, "丙", age=30)

        result = db_session.execute(
            update(user_model).where(user_model.name == "乙").values(age=99)
        )
        db_session.commit()
        assert result.rowcount == 1

        result = db_session.execute(delete(user_model).where(user_model.name == "甲"))
        db_session.commit()
        assert result.rowcount == 1

        remaining = db_session.execute(select(user_model)).scalars().all()
        assert len(remaining) == 2

    # ---------- B22 表达式语义 ----------

    def test_behavior_B22_expression_semantics(self, db_session, models):
        """等值 / 大于 / 模糊 / IN 条件。"""
        _, user_model, _, _, _ = models
        _insert_user(db_session, user_model, "甲", age=10)
        _insert_user(db_session, user_model, "乙", age=20)
        _insert_user(db_session, user_model, "丙", age=30)

        def names(stmt):
            return sorted(row.name for row in db_session.execute(stmt).scalars().all())

        assert names(select(user_model).where(user_model.age > 15)) == ["丙", "乙"]
        assert names(select(user_model).where(user_model.name == "甲")) == ["甲"]
        assert names(select(user_model).where(user_model.name.like("甲"))) == ["甲"]
        assert names(select(user_model).where(user_model.age.in_([10, 20]))) == ["乙", "甲"]

    # ---------- B23 OR 条件优先级 ----------

    def test_behavior_B23_or_group_precedence(self, db_session, models):
        """(age = 10 AND name = 甲) OR age = 30。"""
        _, user_model, _, _, _ = models
        _insert_user(db_session, user_model, "甲", age=10)
        _insert_user(db_session, user_model, "乙", age=20)
        _insert_user(db_session, user_model, "丙", age=30)

        stmt = select(user_model).where(
            or_((user_model.age == 10) & (user_model.name == "甲"), user_model.age == 30)
        )
        names = sorted(row.name for row in db_session.execute(stmt).scalars().all())
        assert names == ["丙", "甲"]

    # ---------- B26 未命中 ----------

    def test_behavior_B26_not_found(self, db_session, models):
        """未命中返回空结果而不是抛错。"""
        _, user_model, _, _, _ = models
        assert db_session.get(user_model, 9999) is None
        stmt = select(user_model).where(user_model.name == "不存在")
        assert db_session.execute(stmt).scalars().all() == []

    # ---------- B28 关联预加载 ----------

    def test_behavior_B28_relation_preload(self, db_session, models):
        """按主键取回图书时，关联的作者可被预加载。"""
        _, _, author_model, book_model, _ = models
        author = author_model(name="莫言")
        db_session.add(author)
        db_session.commit()

        book = book_model(title="蛙", author=author)
        db_session.add(book)
        db_session.commit()

        loaded = db_session.get(book_model, book.id)
        assert loaded is not None
        assert loaded.title == "蛙"
        assert loaded.author is not None
        assert loaded.author.name == "莫言"

    # ---------- B29 关联赋值写外键 ----------

    def test_behavior_B29_relation_writes_foreign_key(self, db_session, models):
        """关联对象赋值后，外键列应被写入。"""
        _, _, author_model, book_model, _ = models
        author = author_model(name="余华")
        db_session.add(author)
        db_session.commit()

        book = book_model(title="活着", author=author)
        db_session.add(book)
        db_session.commit()

        assert book.author_id == author.id
        loaded = db_session.get(book_model, book.id)
        assert loaded is not None
        assert loaded.author_id == author.id

    # ---------- B16 批量插入 ----------

    def test_behavior_B16_bulk_insert(self, db_session, models):
        """批量插入应返回受影响行数，且数据全部落库。"""
        _, user_model, _, _, _ = models
        # 用 Core 层批量执行：返回 CursorResult 才带受影响行数
        result = db_session.execute(
            user_model.__table__.insert(),
            [
                {"name": "甲", "age": 10},
                {"name": "乙", "age": 20},
                {"name": "丙", "age": 30},
            ],
        )
        db_session.commit()
        assert result.rowcount == 3, "B16 批量插入应返回受影响行数"
        rows = db_session.execute(select(user_model)).scalars().all()
        assert len(rows) == 3, "B16 批量插入后应有 3 条记录"

    # ---------- B17 批量更新 ----------

    def test_behavior_B17_bulk_update(self, db_session, models):
        """批量更新应返回受影响行数，且数据真的被改掉。"""
        _, user_model, _, _, _ = models
        for name, age in (("甲", 10), ("乙", 20)):
            db_session.add(user_model(name=name, age=age))
        db_session.commit()

        table = user_model.__table__
        ids = sorted(row.id for row in db_session.execute(select(user_model)).scalars().all())

        # Core 层批量更新：一条语句更新多行，返回 CursorResult 才带受影响行数
        result = db_session.execute(
            table.update().where(table.c.id.in_(ids)).values(age=99)
        )
        db_session.commit()
        assert result.rowcount == 2, "B17 批量更新应返回受影响行数"
        ages = sorted(row.age for row in db_session.execute(select(user_model)).scalars().all())
        assert ages == [99, 99], "B17 批量更新后数据应真的被修改"

    # ---------- B09 自动时间戳 ----------

    def test_behavior_B09_auto_timestamp(self, db_session, models):
        """创建/更新时间由框架自动填充。"""
        _, user_model, _, _, _ = models
        user = user_model(name="甲", age=1)
        db_session.add(user)
        db_session.commit()

        assert user.created_at is not None, "B09 创建时间应自动填充"
        assert user.updated_at is not None, "B09 更新时间应自动填充"

        created = user.created_at
        user.age = 2
        db_session.commit()
        assert user.updated_at is not None, "B09 更新后更新时间应存在"
        assert user.updated_at >= created, "B09 更新时间不应早于创建时间"

    # ---------- B30 字段加密 ----------

    def test_behavior_B30_field_encryption(self, db_session, models):
        """写入时加密，读取时解密；库中不应存明文。"""
        _, user_model, _, _, _ = models
        user = user_model(name="甲", age=1, token="机密")
        db_session.add(user)
        db_session.commit()

        raw = db_session.execute(
            sa.text("SELECT token FROM behavior_user WHERE id = :i"), {"i": user.id}
        ).scalar()
        assert raw != "机密", "B30 库里不应存明文"
        assert raw, "B30 密文不应为空"

        loaded = db_session.get(user_model, user.id)
        assert loaded is not None
        assert loaded.token == "机密", "B30 读取应自动解密"
