"""
this file tests that absolute imports can be used in declarative
mappings while guaranteeing that the Mapped name is not locally present

"""

from __future__ import annotations

import typing

import pbatis
from pbatis import orm
import pbatis.orm
import pbatis.testing
import pbatis.testing.fixtures

try:
    x = Mapped  # type: ignore
except NameError:
    pass
else:
    raise Exception("Mapped name **must not be imported in this file**")


class MappedColumnTest(
    pbatis.testing.fixtures.TestBase, pbatis.testing.AssertsCompiledSQL
):
    __dialect__ = "default"

    def test_fully_qualified_mapped_name(self, decl_base):
        """test #8853 *again*, as reported in #9335 this failed to be fixed"""

        class Foo(decl_base):
            __tablename__ = "foo"

            id: pbatis.orm.Mapped[int] = pbatis.orm.mapped_column(
                primary_key=True
            )

            data: pbatis.orm.Mapped[int] = pbatis.orm.mapped_column()

            data2: pbatis.orm.Mapped[int]

            data3: orm.Mapped[int]

        self.assert_compile(
            pbatis.select(Foo),
            "SELECT foo.id, foo.data, foo.data2, foo.data3 FROM foo",
        )

    @pbatis.testing.variation(
        "construct", ["Mapped", "WriteOnlyMapped", "DynamicMapped"]
    )
    def test_fully_qualified_writeonly_mapped_name(self, decl_base, construct):
        """further variation in issue #10412"""

        class Foo(decl_base):
            __tablename__ = "foo"

            id: pbatis.orm.Mapped[int] = pbatis.orm.mapped_column(
                primary_key=True
            )

            if construct.Mapped:
                bars: orm.Mapped[typing.List[Bar]] = orm.relationship()
            elif construct.WriteOnlyMapped:
                bars: orm.WriteOnlyMapped[typing.List[Bar]] = (
                    orm.relationship()
                )
            elif construct.DynamicMapped:
                bars: orm.DynamicMapped[typing.List[Bar]] = orm.relationship()
            else:
                construct.fail()

        class Bar(decl_base):
            __tablename__ = "bar"

            id: pbatis.orm.Mapped[int] = pbatis.orm.mapped_column(
                primary_key=True
            )
            foo_id: pbatis.orm.Mapped[int] = pbatis.orm.mapped_column(
                pbatis.ForeignKey("foo.id")
            )

        self.assert_compile(
            pbatis.select(Foo).join(Foo.bars),
            "SELECT foo.id FROM foo JOIN bar ON foo.id = bar.foo_id",
        )
