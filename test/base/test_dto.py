from __future__ import annotations

import typing as t

import pytest

from pbatis import Column
from pbatis import create_engine
from pbatis import dto
from pbatis import Integer
from pbatis import select
from pbatis import String
from pbatis.dto import map_rows
from pbatis.orm import DeclarativeBase
from pbatis.orm import Mapped
from pbatis.orm import mapped_column
from pbatis.orm import Session


@dto
class Row:
    id: int
    title: str


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "dto_item"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(50))


@pytest.fixture
def session() -> t.Iterator[Session]:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as s:
        s.add_all([Item(title=f"t{i}") for i in range(5)])
        s.commit()
        yield s


def test_dto_slots_and_no_dict() -> None:
    row = Row(1, "a")
    assert (row.id, row.title) == (1, "a")
    assert not hasattr(row, "__dict__")


def test_dto_helpers() -> None:
    row = Row(2, "b")
    assert row.to_dict() == {"id": 2, "title": "b"}
    assert Row.keys() == ("id", "title")
    assert repr(row) == "Row(id=2, title='b')"
    assert Row.from_rows([(1, "a")]) == [Row(1, "a")]


def test_map_rows_same_order() -> None:
    assert map_rows(Row, [(1, "a")], ["id", "title"]) == [Row(1, "a")]


def test_map_rows_reorders_by_name() -> None:
    assert map_rows(Row, [("a", 1)], ["title", "id"]) == [Row(1, "a")]


def test_map_rows_slices_contiguous_run() -> None:
    assert map_rows(Row, [("x", 1, "a", "y")], ["a", "id", "title", "b"]) == [
        Row(1, "a")
    ]


def test_map_rows_missing_column() -> None:
    with pytest.raises(TypeError, match="title"):
        map_rows(Row, [(1,)], ["id"])


def test_result_dtos(session: Session) -> None:
    rows = session.execute(select(Item.id, Item.title)).dtos(Row)
    assert [r.title for r in rows] == [f"t{i}" for i in range(5)]
    assert not hasattr(rows[0], "__dict__")


def test_result_dtos_reordered(session: Session) -> None:
    rows = session.execute(select(Item.title, Item.id)).dtos(Row)
    assert rows[0].title == "t0"


def test_dtos_matches_orm_values(session: Session) -> None:
    orm = session.execute(select(Item)).scalars().all()
    mapped = session.execute(select(Item.id, Item.title)).dtos(Row)
    assert [(r.id, r.title) for r in mapped] == [(m.id, m.title) for m in orm]


def test_session_dtos_skips_row():
    """Session.dtos 直接出 DTO，与 execute().dtos() 结果一致。"""
    e = create_engine("sqlite://")
    Item.__table__.create(e)
    s = Session(e)
    try:
        s.execute(
            Item.__table__.insert(),
            [{"id": 1, "title": "n1"}, {"id": 2, "title": "n2"}],
        )
        stmt = select(Item.id, Item.title)
        fast = s.dtos(stmt, Row)
        slow = s.execute(stmt).dtos(Row)
        assert [(u.id, u.title) for u in fast] == [(1, "n1"), (2, "n2")]
        assert [u.to_dict() for u in fast] == [u.to_dict() for u in slow]
    finally:
        s.close()


def test_cursor_dtos_applies_type_processors():
    """快路径不能跳过 DBAPI 类型处理器：Date 列必须还是 date。"""
    import datetime

    from pbatis import Date
    from pbatis import Table

    e = create_engine("sqlite://")
    t = Table(
        "dt",
        Base.metadata,
        Column("id", Integer, primary_key=True),
        Column("d", Date),
    )
    Base.metadata.create_all(e)
    d = datetime.date(2026, 12, 6)
    with e.begin() as conn:
        conn.execute(t.insert(), {"id": 1, "d": d})

        @dto
        class RowDTO:
            id: int
            d: datetime.date

        (row,) = conn.execute(select(t.c.id, t.c.d)).dtos(RowDTO)
    assert row.d == d and isinstance(row.d, datetime.date)
