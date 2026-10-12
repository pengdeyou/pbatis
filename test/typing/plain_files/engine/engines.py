from typing import Any
from typing import assert_type
from typing import Unpack

from pbatis import Connection
from pbatis import create_engine
from pbatis import Pool
from pbatis import select
from pbatis import text
from pbatis.engine.base import Engine
from pbatis.engine.cursor import CursorResult


def regular() -> None:
    e = create_engine("sqlite://")

    assert_type(e, Engine)

    with e.connect() as conn:
        assert_type(conn, Connection)

        result = conn.execute(text("select * from table"))

        assert_type(result, CursorResult[Unpack[tuple[Any, ...]]])

    with e.begin() as conn:
        assert_type(conn, Connection)

        result = conn.execute(text("select * from table"))

        assert_type(result, CursorResult[Unpack[tuple[Any, ...]]])

    engine = create_engine("postgresql://scott:tiger@localhost/test")
    status: str = engine.pool.status()
    other_pool: Pool = engine.pool.recreate()
    ce = select(1).compile(e)
    ce.statement
    cc = select(1).compile(conn)
    cc.statement

    print(status, other_pool)
