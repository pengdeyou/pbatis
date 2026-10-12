from __future__ import annotations

from typing import Any
from typing import assert_type
from typing import TYPE_CHECKING
from typing import Unpack

from pybatis import Column
from pybatis import create_engine
from pybatis import Integer
from pybatis import lambda_stmt
from pybatis import MetaData
from pybatis import Result
from pybatis import select
from pybatis import String
from pybatis import Table
from pybatis.engine.cursor import CursorResult
from pybatis.orm import DeclarativeBase
from pybatis.orm import Mapped
from pybatis.orm import mapped_column
from pybatis.sql.lambdas import StatementLambdaElement


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "a"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str]


user_table = Table(
    "user_table", MetaData(), Column("id", Integer), Column("email", String)
)


s1 = select(user_table).where(lambda: user_table.c.id == 5)

s2 = select(User).where(lambda: User.id == 5)

s3 = lambda_stmt(lambda: select(user_table).where(user_table.c.id == 5))

s4 = lambda_stmt(lambda: select(User).where(User.id == 5))

s5 = lambda_stmt(lambda: select(user_table)) + (
    lambda s: s.where(user_table.c.id == 5)
)

s6 = lambda_stmt(lambda: select(User)) + (lambda s: s.where(User.id == 5))


if TYPE_CHECKING:
    assert_type(s5, StatementLambdaElement)

    assert_type(s6, StatementLambdaElement)


e = create_engine("sqlite://")

with e.connect() as conn:
    result = conn.execute(s6)

    if TYPE_CHECKING:
        assert_type(result, CursorResult[Unpack[tuple[Any, ...]]])

    # we can type these like this
    my_result: Result[User] = conn.execute(s6)

    if TYPE_CHECKING:
        # pyright and mypy disagree on the specific type here,
        # mypy sees Result as we said, pyright seems to upgrade it to
        # CursorResult
        assert_type(my_result, Result[User])
