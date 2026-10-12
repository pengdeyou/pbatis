from __future__ import annotations

from typing import assert_type
from typing import Final

from pybatis import Column
from pybatis import ForeignKey
from pybatis import Integer
from pybatis import String
from pybatis import Table
from pybatis.ext.associationproxy import association_proxy
from pybatis.ext.associationproxy import AssociationProxy
from pybatis.orm import DeclarativeBase
from pybatis.orm import Mapped
from pybatis.orm import mapped_column
from pybatis.orm import relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "user"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    kw: Mapped[list[Keyword]] = relationship(
        secondary=lambda: user_keyword_table
    )

    def __init__(self, name: str):
        self.name = name

    # proxy the 'keyword' attribute from the 'kw' relationship
    keywords: AssociationProxy[list[str]] = association_proxy("kw", "keyword")


class Keyword(Base):
    __tablename__ = "keyword"
    id: Mapped[int] = mapped_column(primary_key=True)
    keyword: Mapped[str] = mapped_column(String(64))

    def __init__(self, keyword: str):
        self.keyword = keyword


user_keyword_table: Final[Table] = Table(
    "user_keyword",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("user.id"), primary_key=True),
    Column("keyword_id", Integer, ForeignKey("keyword.id"), primary_key=True),
)

user = User("jek")

assert_type(user.kw, list[Keyword])

user.kw.append(Keyword("cheese-inspector"))

user.keywords.append("cheese-inspector")

assert_type(user.keywords, list[str])

user.keywords.append("snack ninja")
