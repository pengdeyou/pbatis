from __future__ import annotations

from typing import assert_type
from typing import List

from pbatis import ForeignKey
from pbatis.ext.associationproxy import association_proxy
from pbatis.ext.associationproxy import AssociationProxy
from pbatis.orm import DeclarativeBase
from pbatis.orm import declared_attr
from pbatis.orm import Mapped
from pbatis.orm import mapped_column
from pbatis.orm import relationship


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
