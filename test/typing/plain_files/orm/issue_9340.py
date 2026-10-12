from typing import assert_type
from typing import Sequence
from typing import TYPE_CHECKING

from pbatis import create_engine
from pbatis import Select
from pbatis import select
from pbatis.orm import DeclarativeBase
from pbatis.orm import Mapped
from pbatis.orm import mapped_column
from pbatis.orm import Session
from pbatis.orm import with_polymorphic
from pbatis.orm.util import AliasedClass


class Base(DeclarativeBase): ...


class Message(Base):
    __tablename__ = "message"
    __mapper_args__ = {
        "polymorphic_on": "message_type",
        "polymorphic_identity": __tablename__,
    }
    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str]
    message_type: Mapped[str]


class UserComment(Message):
    __mapper_args__ = {
        "polymorphic_identity": "user_comment",
    }
    username: Mapped[str] = mapped_column(nullable=True)


engine = create_engine("postgresql+psycopg2://scott:tiger@localhost/")


def get_messages() -> Sequence[Message]:
    with Session(engine) as session:
        message_query = select(Message)

        if TYPE_CHECKING:
            assert_type(message_query, Select[Message])

        return session.scalars(message_query).all()


def get_poly_messages() -> Sequence[Message]:
    with Session(engine) as session:
        PolymorphicMessage = with_polymorphic(Message, (UserComment,))

        if TYPE_CHECKING:
            assert_type(PolymorphicMessage, AliasedClass[Message])

        poly_query = select(PolymorphicMessage)

        if TYPE_CHECKING:
            assert_type(poly_query, Select[Message])

        return session.scalars(poly_query).all()
