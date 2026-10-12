import typing
from typing import assert_type

from pybatis import Integer
from pybatis import Text
from pybatis.orm import DeclarativeBase
from pybatis.orm import declared_attr
from pybatis.orm import InstrumentedAttribute
from pybatis.orm import Mapped
from pybatis.orm import mapped_column


class Base(DeclarativeBase):
    pass


class HasRelatedDataMixin:
    @declared_attr
    def related_data(cls) -> Mapped[str]:
        return mapped_column(Text(), deferred=True)


class User(HasRelatedDataMixin, Base):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "user"

    @declared_attr.directive
    def __mapper_args__(cls) -> typing.Dict[str, typing.Any]:
        return {}

    id = mapped_column(Integer, primary_key=True)


class Foo(Base):
    __tablename__ = "foo"

    id = mapped_column(Integer, primary_key=True)


u1 = User()

if typing.TYPE_CHECKING:
    assert_type(User.__tablename__, str)

    assert_type(Foo.__tablename__, str)

    assert_type(u1.related_data, str)

    assert_type(User.related_data, InstrumentedAttribute[str])
