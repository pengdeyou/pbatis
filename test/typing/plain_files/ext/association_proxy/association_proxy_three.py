from __future__ import annotations

from typing import assert_type
from typing import List

from pybatis import ForeignKey
from pybatis.ext.associationproxy import association_proxy
from pybatis.ext.associationproxy import AssociationProxy
from pybatis.orm import DeclarativeBase
from pybatis.orm import declared_attr
from pybatis.orm import Mapped
from pybatis.orm import mapped_column
from pybatis.orm import relationship


class Base(DeclarativeBase):
    pass


class Milestone:
    id: Mapped[int] = mapped_column(primary_key=True)

    @declared_attr
    def users(cls) -> Mapped[List["User"]]:
        return relationship("User")

    @declared_attr
    def user_ids(cls) -> AssociationProxy[List[int]]:
        return association_proxy("users", "id")


class BranchMilestone(Milestone, Base):
    __tablename__ = "branch_milestones"


class User(Base):
    __tablename__ = "user"
    id: Mapped[int] = mapped_column(primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branch_milestones.id"))


bm = BranchMilestone()

x1 = bm.user_ids

assert_type(x1, list[int])
