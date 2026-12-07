# i18n.py
# Copyright (C) 2005-2026 the PyBatis authors and contributors
# <see AUTHORS file>
#
# This module is part of PyBatis and is released under
# the MIT License: https://www.opensource.org/licenses/mit-license.php
"""PyBatis 错误信息中文化（sidecar 翻译层）。

不修改 vendored 上游的 ``pbatis.exc`` 模块；通过 ``explain()``
函数把已捕获的异常实例转为更友好的中文提示。

Examples
--------
>>> from pbatis import exc
>>> from pbatis.i18n import explain
>>>
>>> try:
...     raise exc.NoSuchTableError("users")
... except exc.PyBatisError as e:
...     print(explain(e))
'表 users 不存在。'

也支持批量翻译::

>>> from pbatis.i18n import explain_batch
>>> errors = [exc.ArgumentError("bad arg"), exc.OperationalError("conn lost")]
>>> for msg in explain_batch(errors):
...     print(msg)
'参数错误: bad arg'
'操作失败: conn lost'

可定制：传入 ``extra`` 字典可覆盖默认翻译。::

>>> from pbatis.i18n import explain, ERRORS_ZH
>>> ERRORS_ZH["MyCustomError"] = "我的自定义错误"
"""

from __future__ import annotations

from typing import Iterable
from typing import Mapping

# ---- 中英对照翻译表 ----
# 优先匹配子类（按声明顺序）；用 MRO 顺序查找。
ERRORS_ZH: dict[str, str] = {
    # 通用
    "PyBatisError": "PyBatis 错误：{message}",
    # 参数
    "ArgumentError": "参数错误：{message}",
    "DuplicateColumnError": "重复的列定义：{message}",
    "ObjectNotExecutableError": "对象不可执行：{message}",
    "NoSuchModuleError": "找不到驱动模块：{message}（确认驱动已安装）",
    "NoForeignKeysError": "未发现外键：{message}",
    "AmbiguousForeignKeysError": "外键不明确：{message}",
    "ConstraintColumnNotFoundError": "约束引用的列不存在：{message}",
    "CircularDependencyError": "循环依赖：{message}",
    # 编译
    "CompileError": "编译失败：{message}",
    "UnsupportedCompilationError": "当前方言不支持此特性：{message}",
    # 标识符
    "IdentifierError": "标识符错误：{message}",
    # 连接池
    "DisconnectionError": "数据库连接断开：{message}",
    "InvalidatePoolError": "连接池失效：{message}",
    "TimeoutError": "操作超时：{message}",
    # 请求
    "InvalidRequestError": "无效请求：{message}",
    "IllegalStateChangeError": "状态非法变更：{message}",
    "NoInspectionAvailable": "无法检视对象：{message}",
    "NoDBAPILoaded": "DBAPI 未加载：{message}",
    "PendingRollbackError": "存在待回滚事务：{message}",
    "ResourceClosedError": "资源已关闭：{message}",
    "NoSuchColumnError": "列不存在：{message}",
    "AmbiguousColumnError": "列引用不明确：{message}",
    # 结果
    "NoResultFound": "未找到结果：{message}",
    "MultipleResultsFound": "找到多个结果（应只有 1 个）：{message}",
    # 引用
    "NoReferenceError": "无效引用：{message}",
    # 异步
    "AwaitRequired": "需要使用 await：{message}",
    "MissingGreenlet": "缺少 greenlet（pip install greenlet）：{message}",
    # 数据
    "DataError": "数据错误：{message}",
    "OperationalError": "操作失败：{message}",
    "IntegrityError": "完整性约束违反：{message}",
    "InternalError": "数据库内部错误：{message}",
    "ProgrammingError": "SQL 编程错误：{message}",
    "InterfaceError": "DBAPI 接口错误：{message}",
    "NotSupportedError": "不支持的操作：{message}",
    # 表/列
    "NoSuchTableError": "表 {message} 不存在",
    "NoSuchIndexError": "索引 {message} 不存在",
    # 事务
    "InvalidTransaction": "事务状态无效：{message}",
    "LegacyAPIWarning": "使用了已废弃的旧 API：{message}",
    # 自定义
    "ClockMovedBackwardsError": "系统时钟回拨超过容忍阈值：{message}",
}


def explain(
    exc: BaseException,
    lang: str = "zh",
    extra: Mapping[str, str] | None = None,
) -> str:
    """把异常实例转为本地化提示信息。

    Parameters
    ----------
    exc
        异常实例。
    lang
        语言代码，目前仅支持 ``"zh"``（默认）。其它值原样返回 ``str(exc)``。
    extra
        额外的翻译映射，会覆盖 ``ERRORS_ZH``。

    Returns
    -------
    str
        本地化后的提示信息。
    """
    if lang != "zh":
        return str(exc)

    templates: dict[str, str] = {**ERRORS_ZH, **(extra or {})}

    # 按 MRO 查找最具体的翻译
    for cls in type(exc).__mro__:
        name = cls.__name__
        if name in templates:
            try:
                return templates[name].format(
                    message=str(exc) or "(无详细信息)"
                )
            except (KeyError, IndexError):
                return f"[{name}] {exc}"

    # 兜底：返回原异常字符串
    return str(exc)


def explain_batch(
    excs: Iterable[BaseException],
    lang: str = "zh",
    extra: Mapping[str, str] | None = None,
) -> list[str]:
    """批量翻译异常列表。"""
    return [explain(e, lang=lang, extra=extra) for e in excs]


def register(error_class_name: str, template: str) -> None:
    """注册自定义异常的翻译模板。

    Examples
    --------
    >>> from pbatis.i18n import register
    >>> register("MyCustomError", "我的自定义错误：{message}")
    """
    ERRORS_ZH[error_class_name] = template


__all__ = [
    "ERRORS_ZH",
    "explain",
    "explain_batch",
    "register",
]
