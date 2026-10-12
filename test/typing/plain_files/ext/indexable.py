from __future__ import annotations

from datetime import date
from typing import assert_type
from typing import Dict
from typing import List

from pybatis import ARRAY
from pybatis import JSON
from pybatis import Select
from pybatis import select
from pybatis.ext.hybrid import _HybridClassLevelAccessor
from pybatis.ext.hybrid import hybrid_property
from pybatis.ext.indexable import index_property
from pybatis.orm import DeclarativeBase
from pybatis.orm import Mapped
from pybatis.orm import mapped_column


class Base(DeclarativeBase):
    pass


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True)

    tags: Mapped[Dict[str, str]] = mapped_column(JSON)
    topic: hybrid_property[str] = index_property("tags", "topic")

    updates: Mapped[List[date]] = mapped_column(ARRAY[date])
    created_at = index_property(
        "updates", 0, mutable=True, default=date.today()
    )
    updated_at: hybrid_property[date] = index_property("updates", -1)


a = Article(
    tags={"topic": "database", "subject": "programming"},
    updates=[date(2025, 7, 28), date(2025, 7, 29)],
)

assert_type(a.topic, str)

assert_type(Article.topic, _HybridClassLevelAccessor[str])

assert_type(a.created_at, date)

assert_type(a.updated_at, date)

a.created_at = date(2025, 7, 30)

assert_type(Article.created_at, _HybridClassLevelAccessor[date])

assert_type(Article.updated_at, _HybridClassLevelAccessor[date])

stmt = select(Article.id, Article.topic, Article.created_at).where(
    Article.id == 1
)

assert_type(stmt, Select[int, str, date])
