# orm/pagination.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php

"""分页（跨语言行为规范 B19）。

规范要求：

* ``total`` 为满足条件的**总行数**（不受分页参数影响）；
* ``items`` 为当前页数据；
* 页码从 **1** 开始；
* 页码或页大小非法时**回退到默认值**（不抛错）。

用法：

.. code-block:: python

    from pbatis.orm import paginate

    page = paginate(session, select(User).order_by(User.id), page=2, page_size=20)
    page.items   # 当页数据
    page.total   # 满足条件的总行数
    page.pages   # 总页数
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field
from typing import Any
from typing import List
from typing import Optional

from .. import func
from .. import select as sa_select

__all__ = ["Page", "paginate", "DEFAULT_PAGE", "DEFAULT_PAGE_SIZE"]


#: 默认页码。
DEFAULT_PAGE = 1
#: 默认每页条数。
DEFAULT_PAGE_SIZE = 10


@dataclass
class Page:
    """分页结果：当页数据 + 总行数。"""

    #: 当页数据
    items: List[Any] = field(default_factory=list)
    #: 满足条件的总行数
    total: int = 0
    #: 页码（从 1 开始）
    page: int = DEFAULT_PAGE
    #: 每页条数
    page_size: int = DEFAULT_PAGE_SIZE

    @property
    def pages(self) -> int:
        """总页数。"""
        if self.page_size <= 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size

    @property
    def has_next(self) -> bool:
        """是否还有下一页。"""
        return self.page < self.pages

    @property
    def has_prev(self) -> bool:
        """是否有上一页。"""
        return self.page > 1

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self):
        return iter(self.items)

    def __getitem__(self, index):
        return self.items[index]


def paginate(
    session,
    statement,
    page: int = DEFAULT_PAGE,
    page_size: int = DEFAULT_PAGE_SIZE,
    count_statement=None,
) -> Page:
    """分页查询。

    :param session: 会话
    :param statement: 查询语句（``select(...)``）
    :param page: 页码，从 1 开始；非法值回退到 1
    :param page_size: 每页条数；非法值回退到 10
    :param count_statement: 自定义计数语句；默认按查询语句的子查询计数
    :return: :class:`Page`
    """
    current = page if isinstance(page, int) and page >= 1 else DEFAULT_PAGE
    size = (
        page_size
        if isinstance(page_size, int) and page_size >= 1
        else DEFAULT_PAGE_SIZE
    )
    total = 0
    if count_statement is not None:
        total = int(session.execute(count_statement).scalar() or 0)
    else:
        counter = sa_select(func.count()).select_from(statement.subquery())
        total = int(session.execute(counter).scalar() or 0)
    rows = session.execute(
        statement.limit(size).offset((current - 1) * size)
    ).scalars().all()
    return Page(list(rows), total, current, size)
