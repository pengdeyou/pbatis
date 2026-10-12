import typing
from typing import assert_type
from typing import Set

from pybatis import ForeignKey
from pybatis import Integer
from pybatis import String
from pybatis.ext.associationproxy import association_proxy
from pybatis.ext.associationproxy import AssociationProxy
from pybatis.ext.associationproxy import AssociationProxyInstance
from pybatis.orm import DeclarativeBase
from pybatis.orm import Mapped
from pybatis.orm import mapped_column
from pybatis.orm import relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "user"

    id = mapped_column(Integer, primary_key=True)
    name = mapped_column(String, nullable=False)

    addresses: Mapped[Set["Address"]] = relationship()

    email_addresses: AssociationProxy[Set[str]] = association_proxy(
        "addresses", "email"
    )


class Address(Base):
    __tablename__ = "address"

    id = mapped_column(Integer, primary_key=True)
    user_id = mapped_column(ForeignKey("user.id"))
    email = mapped_column(String, nullable=False)


u1 = User()

if typing.TYPE_CHECKING:
    assert_type(User.email_addresses, AssociationProxyInstance[set[str]])

    assert_type(u1.email_addresses, set[str])
