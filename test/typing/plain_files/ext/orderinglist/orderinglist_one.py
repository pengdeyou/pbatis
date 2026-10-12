from __future__ import annotations

import re
from typing import assert_type
from typing import Callable
from typing import Sequence
from typing import TYPE_CHECKING

from pybatis import ForeignKey
from pybatis.ext.orderinglist import ordering_list
from pybatis.ext.orderinglist import OrderingList
from pybatis.orm import DeclarativeBase
from pybatis.orm import Mapped
from pybatis.orm import mapped_column
from pybatis.orm import relationship


class Base(DeclarativeBase):
    pass


def text_to_pos(index: int, items: Sequence[Bullet]) -> int:
    match = re.search(r"(\d+)", items[index].text)
    return int(match[1]) if match else index


pos_from_text = ordering_list("position", ordering_func=text_to_pos)


class Slide(Base):
    __tablename__ = "slide"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]

    bullets: Mapped[list[Bullet]] = relationship(
        "Bullet", order_by="Bullet.position", collection_class=pos_from_text
    )


class Bullet(Base):
    __tablename__ = "bullet"
    id: Mapped[int] = mapped_column(primary_key=True)
    slide_id: Mapped[int] = mapped_column(ForeignKey("slide.id"))
    position: Mapped[int]
    text: Mapped[str]


slide = Slide()


if TYPE_CHECKING:
    assert_type(pos_from_text, Callable[[], OrderingList[Bullet]])

    assert_type(slide.bullets, list[Bullet])
