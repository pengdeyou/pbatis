# ext/horizontal_shard.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""Horizontal sharding support.

Defines a rudimental 'horizontal sharding' system which allows a Session to
distribute queries and persistence operations across multiple databases.

For a usage example, see the :ref:`examples_sharding` example included in
the source distribution.

.. deepalchemy:: The horizontal sharding extension is an advanced feature,
   involving a complex statement -> database interaction as well as
   use of semi-public APIs for non-trivial cases.   Simpler approaches to
   referring to multiple database "shards", most commonly using a distinct
   :class:`_orm.Session` per "shard", should always be considered first
   before using this more complex and less-production-tested system.



"""

from __future__ import annotations

import datetime
import numbers
from dataclasses import dataclass
from dataclasses import field
from typing import Any
from typing import Callable
from typing import Dict
from typing import Iterable
from typing import List
from typing import Optional
from typing import Protocol
from typing import Tuple
from typing import Type
from typing import TYPE_CHECKING
from typing import TypeVar
from typing import Union

from .. import event
from .. import exc
from .. import inspect
from .. import util
from ..orm import PassiveFlag
from ..orm._typing import OrmExecuteOptionsParameter
from ..orm.interfaces import ORMOption
from ..orm.mapper import Mapper
from ..orm.query import Query
from ..orm.session import _BindArguments
from ..orm.session import _PKIdentityArgument
from ..orm.session import Session
from ..util.typing import Self
from ..util.typing import TupleAny
from ..util.typing import TypeVarTuple
from ..util.typing import Unpack

if TYPE_CHECKING:
    from ..engine.base import Connection
    from ..engine.base import Engine
    from ..engine.base import OptionEngine
    from ..engine.result import Result
    from ..orm import LoaderCallableStatus
    from ..orm._typing import _O
    from ..orm.bulk_persistence import _BulkUDCompileState
    from ..orm.context import QueryContext
    from ..orm.session import _EntityBindKey
    from ..orm.session import _SessionBind
    from ..orm.session import ORMExecuteState
    from ..orm.state import InstanceState
    from ..sql import Executable
    from ..sql.elements import ClauseElement

__all__ = [
    "ShardedSession",
    "ShardedQuery",
    "SortKey",
    "ShardedPage",
]

_T = TypeVar("_T", bound=Any)
_Ts = TypeVarTuple("_Ts")


ShardIdentifier = str


@dataclass
class SortKey:
    """跨分片排序键（按列名指定）。

    与 Go 版 ``sharding.SortKey{Column, Desc}`` 语义一致：``column`` 可以是
    ORM 属性名，也可以是数据库列名（内部会做一次映射）。

    >>> SortKey("amount", desc=True)
    SortKey(column='amount', desc=True)
    """

    column: str
    desc: bool = False


class ShardedPage:
    """跨分片分页结果（当页数据 + 全部匹配行数）。

    ``total`` 是**全部**匹配行数，不是当页条数；越界页返回空页但 total 不变。
    """

    __slots__ = ("items", "total", "page", "page_size")

    def __init__(
        self,
        items: Iterable[Any],
        total: int,
        page: int,
        page_size: int,
    ) -> None:
        self.items: List[Any] = list(items)
        self.total = total
        self.page = page
        self.page_size = page_size

    @property
    def rows(self) -> List[Any]:
        """兼容命名：当页数据。"""
        return self.items

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self):
        return iter(self.items)

    def __getitem__(self, item):
        return self.items[item]

    def __repr__(self) -> str:
        return (
            "ShardedPage(page=%r, page_size=%r, total=%r, items=%r)"
            % (self.page, self.page_size, self.total, self.items)
        )


class ShardChooser(Protocol):
    def __call__(
        self,
        mapper: Optional[Mapper[_T]],
        instance: Any,
        clause: Optional[ClauseElement],
    ) -> Any: ...


class IdentityChooser(Protocol):
    def __call__(
        self,
        mapper: Mapper[_T],
        primary_key: _PKIdentityArgument,
        *,
        lazy_loaded_from: Optional[InstanceState[Any]],
        execution_options: OrmExecuteOptionsParameter,
        bind_arguments: _BindArguments,
        **kw: Any,
    ) -> Any: ...


class ShardedQuery(Query[_T]):
    """Query class used with :class:`.ShardedSession`.

    .. legacy:: The :class:`.ShardedQuery` is a subclass of the legacy
       :class:`.Query` class.   The :class:`.ShardedSession` now supports
       2.0 style execution via the :meth:`.ShardedSession.execute` method.

    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        assert isinstance(self.session, ShardedSession)

        self.identity_chooser = self.session.identity_chooser
        self.execute_chooser = self.session.execute_chooser
        self._shard_id = None

    def set_shard(self, shard_id: ShardIdentifier) -> Self:
        """Return a new query, limited to a single shard ID.

        All subsequent operations with the returned query will
        be against the single shard regardless of other state.

        The shard_id can be passed for a 2.0 style execution to the
        bind_arguments dictionary of :meth:`.Session.execute`::

            results = session.execute(stmt, bind_arguments={"shard_id": "my_shard"})

        """  # noqa: E501
        return self.execution_options(_sa_shard_id=shard_id)


class ShardedSession(Session):
    shard_chooser: ShardChooser
    identity_chooser: IdentityChooser
    execute_chooser: Callable[[ORMExecuteState], Iterable[Any]]

    def __init__(
        self,
        shard_chooser: ShardChooser,
        identity_chooser: Optional[IdentityChooser] = None,
        execute_chooser: Optional[
            Callable[[ORMExecuteState], Iterable[Any]]
        ] = None,
        shards: Optional[Dict[str, Any]] = None,
        query_cls: Type[Query[_T]] = ShardedQuery,
        *,
        id_chooser: Optional[
            Callable[[Query[_T], Iterable[_T]], Iterable[Any]]
        ] = None,
        query_chooser: Optional[Callable[[Executable], Iterable[Any]]] = None,
        **kwargs: Any,
    ) -> None:
        """Construct a ShardedSession.

        :param shard_chooser: A callable which, passed a Mapper, a mapped
          instance, and possibly a SQL clause, returns a shard ID.  This id
          may be based off of the attributes present within the object, or on
          some round-robin scheme. If the scheme is based on a selection, it
          should set whatever state on the instance to mark it in the future as
          participating in that shard.

        :param identity_chooser: A callable, passed a Mapper and primary key
         argument, which should return a list of shard ids where this
         primary key might reside.

          .. versionchanged:: 2.0  The ``identity_chooser`` parameter
             supersedes the ``id_chooser`` parameter.

        :param execute_chooser: For a given :class:`.ORMExecuteState`,
          returns the list of shard_ids
          where the query should be issued.  Results from all shards returned
          will be combined together into a single listing.

          .. versionchanged:: 1.4  The ``execute_chooser`` parameter
             supersedes the ``query_chooser`` parameter.

        :param shards: A dictionary of string shard names
          to :class:`~pbatis.engine.Engine` objects.

        """
        super().__init__(query_cls=query_cls, **kwargs)

        event.listen(
            self, "do_orm_execute", execute_and_instances, retval=True
        )
        self.shard_chooser = shard_chooser

        if id_chooser:
            _id_chooser = id_chooser
            util.warn_deprecated(
                "The ``id_chooser`` parameter is deprecated; "
                "please use ``identity_chooser``.",
                "2.0",
            )

            def _legacy_identity_chooser(
                mapper: Mapper[_T],
                primary_key: _PKIdentityArgument,
                *,
                lazy_loaded_from: Optional[InstanceState[Any]],
                execution_options: OrmExecuteOptionsParameter,
                bind_arguments: _BindArguments,
                **kw: Any,
            ) -> Any:
                q = self.query(mapper)
                if lazy_loaded_from:
                    q = q._set_lazyload_from(lazy_loaded_from)
                return _id_chooser(q, primary_key)

            self.identity_chooser = _legacy_identity_chooser
        elif identity_chooser:
            self.identity_chooser = identity_chooser
        else:
            raise exc.ArgumentError(
                "identity_chooser or id_chooser is required"
            )

        if query_chooser:
            _query_chooser = query_chooser
            util.warn_deprecated(
                "The ``query_chooser`` parameter is deprecated; "
                "please use ``execute_chooser``.",
                "1.4",
            )
            if execute_chooser:
                raise exc.ArgumentError(
                    "Can't pass query_chooser and execute_chooser "
                    "at the same time."
                )

            def _default_execute_chooser(
                orm_context: ORMExecuteState,
            ) -> Iterable[Any]:
                return _query_chooser(orm_context.statement)

            if execute_chooser is None:
                execute_chooser = _default_execute_chooser

        if execute_chooser is None:
            raise exc.ArgumentError(
                "execute_chooser or query_chooser is required"
            )
        self.execute_chooser = execute_chooser
        self.__shards: Dict[ShardIdentifier, _SessionBind] = {}
        if shards is not None:
            for k in shards:
                self.bind_shard(k, shards[k])

    def _identity_lookup(
        self,
        mapper: Mapper[_O],
        primary_key_identity: Union[Any, Tuple[Any, ...]],
        identity_token: Optional[Any] = None,
        passive: PassiveFlag = PassiveFlag.PASSIVE_OFF,
        lazy_loaded_from: Optional[InstanceState[Any]] = None,
        execution_options: OrmExecuteOptionsParameter = util.EMPTY_DICT,
        bind_arguments: Optional[_BindArguments] = None,
        **kw: Any,
    ) -> Union[Optional[_O], LoaderCallableStatus]:
        """override the default :meth:`.Session._identity_lookup` method so
        that we search for a given non-token primary key identity across all
        possible identity tokens (e.g. shard ids).

        .. versionchanged:: 1.4  Moved :meth:`.Session._identity_lookup` from
           the :class:`_query.Query` object to the :class:`.Session`.

        """

        if identity_token is not None:
            obj = super()._identity_lookup(
                mapper,
                primary_key_identity,
                identity_token=identity_token,
                **kw,
            )

            return obj
        else:
            for shard_id in self.identity_chooser(
                mapper,
                primary_key_identity,
                lazy_loaded_from=lazy_loaded_from,
                execution_options=execution_options,
                bind_arguments=dict(bind_arguments) if bind_arguments else {},
            ):
                obj2 = super()._identity_lookup(
                    mapper,
                    primary_key_identity,
                    identity_token=shard_id,
                    lazy_loaded_from=lazy_loaded_from,
                    **kw,
                )
                if obj2 is not None:
                    return obj2

            return None

    def _choose_shard_and_assign(
        self,
        mapper: Optional[_EntityBindKey[_O]],
        instance: Any,
        **kw: Any,
    ) -> Any:
        if instance is not None:
            state = inspect(instance)
            if state.key:
                token = state.key[2]
                assert token is not None
                return token
            elif state.identity_token:
                return state.identity_token

        assert isinstance(mapper, Mapper)
        shard_id = self.shard_chooser(mapper, instance, **kw)
        if instance is not None:
            state.identity_token = shard_id
        return shard_id

    def connection_callable(
        self,
        mapper: Optional[Mapper[_T]] = None,
        instance: Optional[Any] = None,
        shard_id: Optional[ShardIdentifier] = None,
        **kw: Any,
    ) -> Connection:
        """Provide a :class:`_engine.Connection` to use in the unit of work
        flush process.

        """

        if shard_id is None:
            shard_id = self._choose_shard_and_assign(mapper, instance)

        if self.in_transaction():
            trans = self.get_transaction()
            assert trans is not None
            return trans.connection(mapper, shard_id=shard_id)
        else:
            bind = self.get_bind(
                mapper=mapper, shard_id=shard_id, instance=instance
            )

            if isinstance(bind, Engine):
                return bind.connect(**kw)
            else:
                assert isinstance(bind, Connection)
                return bind

    def get_bind(
        self,
        mapper: Optional[_EntityBindKey[_O]] = None,
        *,
        shard_id: Optional[ShardIdentifier] = None,
        instance: Optional[Any] = None,
        clause: Optional[ClauseElement] = None,
        **kw: Any,
    ) -> _SessionBind:
        if shard_id is None:
            shard_id = self._choose_shard_and_assign(
                mapper, instance=instance, clause=clause
            )
            assert shard_id is not None
        return self.__shards[shard_id]

    def bind_shard(
        self, shard_id: ShardIdentifier, bind: Union[Engine, OptionEngine]
    ) -> None:
        self.__shards[shard_id] = bind

    # ------------------------------------------------------------------
    # 跨分片全局排序 / 分页
    # ------------------------------------------------------------------

    def execute_sorted(
        self,
        statement: Any,
        sort_key: Optional[Union[SortKey, Iterable[SortKey]]] = None,
    ) -> List[Any]:
        """跨分片查询并做**全局排序**，返回实体列表。

        分片内的 ORDER BY 只保证分片内有序，**不构成全局有序**，
        因此必须合并全部结果后再统一排序（与 Go / PHP / Java 语义一致）。

        :param statement: 待执行的查询（通常是 ``select(Model)``）
        :param sort_key: 排序键；不给则取语句自身的 ``order_by()``
        """
        keys = self._resolve_sort_keys(statement, sort_key)
        # 去掉分页子句：跨分片分页必须先合并全部结果，再统一切片
        stmt = _strip_pagination(statement)
        rows = list(self.execute(stmt).scalars().all())
        for key in reversed(keys):
            rows.sort(
                key=lambda row, k=key: _SortValue(_row_value(row, k.column)),
                reverse=key.desc,
            )
        return rows

    def execute_page(
        self,
        statement: Any,
        sort_key: Optional[Union[SortKey, Iterable[SortKey]]] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
    ) -> ShardedPage:
        """跨分片分页：查询 → 全局排序 → 统一切片。

        分片内各自 LIMIT 会切错数据（既不是全局第 N 页也不是全量），
        所以这里先取回全部结果再切片。

        分页窗口二选一：

        * 显式给 ``page`` / ``page_size``（页码从 1 开始）
        * 语句自带 ``offset()`` / ``limit()`` —— 按**全局**解释

        :param page: 页码，从 1 开始
        :param page_size: 每页条数
        """
        rows = self.execute_sorted(statement, sort_key)
        total = len(rows)
        offset, limit = _page_window(statement, page, page_size)
        current_page = page if page is not None else 1
        if offset >= total:
            return ShardedPage([], total, current_page, limit or 0)
        end = total if limit is None else offset + limit
        return ShardedPage(
            rows[offset:end], total, current_page, limit if limit is not None else 0
        )

    def _resolve_sort_keys(
        self,
        statement: Any,
        sort_key: Optional[Union[SortKey, Iterable[SortKey]]],
    ) -> List[SortKey]:
        if sort_key is None:
            return _sort_keys_from_statement(statement)
        if isinstance(sort_key, SortKey):
            return [sort_key]
        return list(sort_key)


class set_shard_id(ORMOption):
    """a loader option for statements to apply a specific shard id to the
    primary query as well as for additional relationship and column
    loaders.

    The :class:`_horizontal.set_shard_id` option may be applied using
    the :meth:`_sql.Executable.options` method of any executable statement::

        stmt = (
            select(MyObject)
            .where(MyObject.name == "some name")
            .options(set_shard_id("shard1"))
        )

    Above, the statement when invoked will limit to the "shard1" shard
    identifier for the primary query as well as for all relationship and
    column loading strategies, including eager loaders such as
    :func:`_orm.selectinload`, deferred column loaders like :func:`_orm.defer`,
    and the lazy relationship loader :func:`_orm.lazyload`.

    In this way, the :class:`_horizontal.set_shard_id` option has much wider
    scope than using the "shard_id" argument within the
    :paramref:`_orm.Session.execute.bind_arguments` dictionary.


    .. versionadded:: 2.0.0

    """

    __slots__ = ("shard_id", "propagate_to_loaders")

    def __init__(
        self, shard_id: ShardIdentifier, propagate_to_loaders: bool = True
    ):
        """Construct a :class:`_horizontal.set_shard_id` option.

        :param shard_id: shard identifier
        :param propagate_to_loaders: if left at its default of ``True``, the
         shard option will take place for lazy loaders such as
         :func:`_orm.lazyload` and :func:`_orm.defer`; if False, the option
         will not be propagated to loaded objects. Note that :func:`_orm.defer`
         always limits to the shard_id of the parent row in any case, so the
         parameter only has a net effect on the behavior of the
         :func:`_orm.lazyload` strategy.

        """
        self.shard_id = shard_id
        self.propagate_to_loaders = propagate_to_loaders


#: 实体类 → {列名或属性名: 属性名} 的映射缓存
_ATTR_KEY_CACHE: Dict[Any, Dict[str, str]] = {}


def _strip_pagination(statement: Any) -> Any:
    """去掉语句上的 LIMIT / OFFSET。

    跨分片分页必须先合并**全部**结果再统一切片；否则每个分片各自 LIMIT，
    合并后既不是全局第 N 页，也不是全量。
    """
    limit = getattr(statement, "_limit_clause", None)
    offset = getattr(statement, "_offset_clause", None)
    if limit is None and offset is None:
        return statement
    if hasattr(statement, "limit") and hasattr(statement, "offset"):
        return statement.limit(None).offset(None)
    return statement


def _literal_int(clause: Any) -> Optional[int]:
    """取 SQL 子句里的字面量整数（支持 bindparam 形式）。"""
    if clause is None:
        return None
    value = getattr(clause, "value", clause)
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def _page_window(
    statement: Any,
    page: Optional[int],
    page_size: Optional[int],
) -> Tuple[int, Optional[int]]:
    """算出全局分页窗口（offset, limit）。

    显式传 page / page_size 优先；否则用语句自带的 offset() / limit()，
    并按**全局**解释（不是每个分片各自切）。
    """
    if page is not None or page_size is not None:
        current = page if page is not None and page > 0 else 1
        size = page_size if page_size is not None else 10
        if size <= 0:
            return 0, None
        return (current - 1) * size, size

    offset = _literal_int(getattr(statement, "_offset_clause", None)) or 0
    limit = _literal_int(getattr(statement, "_limit_clause", None))
    return offset, limit


def _sort_keys_from_statement(statement: Any) -> List[SortKey]:
    """从语句自身的 ``order_by()`` 推导排序键。"""
    clauses = getattr(statement, "_order_by_clauses", None) or ()
    try:
        from ..sql import operators as _operators

        desc_op = _operators.desc_op
    except Exception:  # pragma: no cover - 极端情况退回升序
        desc_op = None

    keys: List[SortKey] = []
    for clause in clauses:
        element = getattr(clause, "element", clause)
        modifier = getattr(clause, "modifier", None)
        column = getattr(element, "key", None) or getattr(element, "name", None)
        if not column:
            continue
        keys.append(
            SortKey(column=column, desc=desc_op is not None and modifier is desc_op)
        )
    return keys


def _resolve_attr_key(row: Any, column: str) -> Optional[str]:
    """把「数据库列名」或「属性名」解析成实体属性名。"""
    state = getattr(row, "_sa_instance_state", None)
    if state is None:
        return None
    mapper = state.mapper
    cls = type(row)
    cache = _ATTR_KEY_CACHE.get(cls)
    if cache is None:
        cache = {}
        for attr_name, prop in mapper.column_attrs.items():
            cache[attr_name] = attr_name
            for col in prop.columns:
                cache.setdefault(col.name, attr_name)
        _ATTR_KEY_CACHE[cls] = cache
    return cache.get(column)


def _row_value(row: Any, column: str) -> Any:
    """取结果行上某列的值。"""
    attr = _resolve_attr_key(row, column)
    if attr is not None:
        return getattr(row, attr)
    mapping = getattr(row, "_mapping", None)
    if mapping is not None:
        try:
            return mapping[column]
        except KeyError:
            pass
    raise exc.ArgumentError("排序列不存在：%s" % column)


def _compare_values(a: Any, b: Any) -> int:
    """比较两个值：数值按大小、字符串按字典序、时间按先后。"""
    if a is None and b is None:
        return 0
    if a is None:
        return -1
    if b is None:
        return 1
    if isinstance(a, numbers.Number) and isinstance(b, numbers.Number):
        return (a > b) - (a < b)
    if isinstance(a, str) and isinstance(b, str):
        return (a > b) - (a < b)
    if isinstance(a, datetime.datetime) and isinstance(b, datetime.datetime):
        return (a > b) - (a < b)
    if isinstance(a, datetime.date) and isinstance(b, datetime.date):
        return (a > b) - (a < b)
    # 兜底：按字符串比较
    sa_, sb_ = str(a), str(b)
    return (sa_ > sb_) - (sa_ < sb_)


class _SortValue:
    """排序键包装：让 Python 的 sort 支持跨类型比较。"""

    __slots__ = ("value",)

    def __init__(self, value: Any) -> None:
        self.value = value

    def __lt__(self, other: "_SortValue") -> bool:
        return _compare_values(self.value, other.value) < 0

    def __eq__(self, other: Any) -> bool:
        return _compare_values(self.value, other.value) == 0


def execute_and_instances(
    orm_context: ORMExecuteState,
) -> Result[Unpack[TupleAny]]:
    active_options: Union[
        None,
        QueryContext.default_load_options,
        Type[QueryContext.default_load_options],
        _BulkUDCompileState.default_update_options,
        Type[_BulkUDCompileState.default_update_options],
    ]

    if orm_context.is_select:
        active_options = orm_context.load_options

    elif orm_context.is_update or orm_context.is_delete:
        active_options = orm_context.update_delete_options
    else:
        active_options = None

    session = orm_context.session
    assert isinstance(session, ShardedSession)

    def iter_for_shard(
        shard_id: ShardIdentifier,
    ) -> Result[Unpack[TupleAny]]:
        bind_arguments = dict(orm_context.bind_arguments)
        bind_arguments["shard_id"] = shard_id

        orm_context.update_execution_options(identity_token=shard_id)
        return orm_context.invoke_statement(bind_arguments=bind_arguments)

    for orm_opt in orm_context._non_compile_orm_options:
        # TODO: if we had an ORMOption that gets applied at ORM statement
        # execution time, that would allow this to be more generalized.
        # for now just iterate and look for our options
        if isinstance(orm_opt, set_shard_id):
            shard_id = orm_opt.shard_id
            break
    else:
        if active_options and active_options._identity_token is not None:
            shard_id = active_options._identity_token
        elif "_sa_shard_id" in orm_context.execution_options:
            shard_id = orm_context.execution_options["_sa_shard_id"]
        elif "shard_id" in orm_context.bind_arguments:
            shard_id = orm_context.bind_arguments["shard_id"]
        else:
            shard_id = None

    if shard_id is not None:
        return iter_for_shard(shard_id)
    else:
        partial = []
        for shard_id in session.execute_chooser(orm_context):
            result_ = iter_for_shard(shard_id)
            partial.append(result_)
        return partial[0].merge(*partial[1:])
