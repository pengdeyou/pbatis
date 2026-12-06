"""原生快通道的入口：`pbatis.core`。

真正的实现是可选依赖 `pbatis-core`（Rust 扩展），它把「查询 → JSON bytes」
整段放在原生侧完成，不构造 Python 对象。没装扩展时导入本模块会给出明确提示，
业务侧可以用 :func:`pbatis.native` 探测后再决定是否走这条通道。
"""

try:
    from pbatis_core import Pool, dialects, query_count, query_json
except ImportError as exc:  # pragma: no cover - 取决于是否装了扩展
    raise ImportError(
        "pbatis.core 需要原生扩展，请先安装：pip install pbatis-core"
    ) from exc

__all__ = ["query_json", "query_count", "dialects", "Pool"]

#: 扩展的协议版本，用于上层做兼容判断。
try:
    from pbatis_core import __protocol__ as protocol  # noqa: F401
except ImportError:  # pragma: no cover
    protocol = 0
