=========
CHANGELOG
=========

1.3.2
=====

* **新增 ``pbatis.core.stream_json()``.** 分块只读查询：返回可迭代对象，每块是
  一块 JSON bytes，拼起来与 ``query_json()`` 逐字节一致。返回的对象带 ``close()``，
  客户端断开时调它就能让生产端立刻收手（需要 ``pbatis-core>=0.11.0``）。
* 老版本 core 上调它会明确提示升级，不会给个看不懂的 ``AttributeError``。

1.3.0
=====

* **新增 ``pbatis.core.query_arrow()``.** 只读查询直接返回带 schema 的 Arrow IPC
  stream，配合 ``pboot.web.arrow_bytes_response()`` 交给前端
  ``tableFromIPC()``。``arrow_available()`` 用于探测；目前 sqlite 接好，其它方言
  明确报错。类型按列推断（整数 / 浮点 / 文本 / 二进制 / NULL）。
* **定位**：Arrow 省的不是服务端时间——1 万行 5 列 json 16.8ms / 874KB，
  arrow 22.3ms / 613KB，服务端多花约 33% 换体积 -30%，收益在客户端解码。
  默认仍是 JSON，按需切。

1.2.12
======

* **``pbatis.core`` 默认池化.** ``query_json`` / ``query_count`` / ``execute`` 现在
  复用同 dsn 的连接池。一次查询新建连接的固定开销实测 330–560us，池化后 1 行查询
  465us → 87us（-81%），1 万行 15.0ms → 9.1ms。内存库与 DuckDB 回退不池化，
  ``pooled=False`` 可显式关闭。
* **新增 ``pool_for()`` / ``close_pools()``.** 池按 ``(dsn, readonly, size)`` 缓存，
  进程内共享。

1.2.11
======

* **修正错误码文档链接的路径.** 1.2.10 写成 ``/latest/errors/index.html``，与仓库既有
  的 ``/en/latest/...`` 约定不一致；现改为
  ``https://docs.pbatis.org/en/latest/errors.html#error-<code>``。

1.2.10
======

* **异常信息的文档链接改为本项目自己的文档站.** 之前每个带错误码的异常都以
  "Background on this error at: https://<上游>.me/e/.../<code>" 结尾，指向别人的站点、
  版本段也对不上。现在统一指向
  ``https://docs.pbatis.org/en/latest/errors.html#error-<code>``，前缀收在
  ``pbatis.exc._error_doc_url`` 一处。
* **``pbatis.exc._version_token`` 删除.** 它只为拼上面那个链接的版本段存在，
  链接改造后无用途；对应测试用例一并移除。

1.2.9
=====

* **没装 greenlet 的环境不再误红.** ``test/ext/asyncio/test_greenlet_helpers.py``
  依赖 greenlet，而 greenlet 在运行期才 lazy 导入；没有 greenlet 的 CI 分片里 16 个
  用例全部 ImportError。``test/conftest.py`` 现在检测不到 greenlet 时整文件不收集，
  装了 greenlet 的分片照常全跑。

1.2.8
=====

* **CI 全绿.** ``Run tests`` / ``pep484`` / ``pep8`` 三条流水线全部通过：修复 10 个失败
  用例与 4 个收集错误，mypy 从 48 个错误清零，flake8 / black / slotscheck / tools
  六项检查全过。
* **``fastjson.install_default()`` 修复** — 该函数此前调用即 ``ImportError``（去
  ``pbatis.util`` 找不存在的 ``json`` 子模块）。现在改为模块级钩子
  ``default_serializer`` / ``default_deserializer``，``pbatis.JSON`` 的默认回退也走这两个
  钩子，orjson 实现真正生效。
* **类型注解补全** — 多重继承下的 ``__slots__`` / ``_role_name``、
  ``pbatis.core`` 的原生快通道、``ext.snowflake`` 各模块均补齐注解；
  ``pbatis_core`` / ``duckdb`` / ``orjson`` 的缺失存根统一收敛到 pyproject 覆盖。
* **``slotscheck`` 配置修正** — ``exclude-modules`` 只接受单条正则，原先的多行写法实际
  未排除任何模块。
* **``tools/generate_proxy_methods.py``** — 修掉顶层 re-export 造成的
  ``KeyError: 'scoped_session'``。
* **测试调整** — ``test_greenlet_helpers.py`` 改为同步用例，类继承
  ``fixtures.TestBase``（此前从未被收集）。

1.0.0 (2026-10-12)
==================

* **Fork start.** PyBatis 1.0.0 forked from the upstream ORM/Core SQL
  toolkit at upstream version 2.1.5.
* **Version reset to 1.0.0** to mark the start of PyBatis's independent
  versioning scheme. PyBatis versions no longer track upstream version
  numbers.
* **Full rebrand.** Every package identifier, brand word, comment,
  environment-variable name, and project URL has been replaced with the
  PyBatis equivalent. The codebase no longer mentions the upstream
  project by name in any location.
* **License rewritten** as a standard MIT text attributed to "PyBatis
  maintainer and contributors".
* **Authors file rewritten** to credit the PyBatis maintainer and the 26
  foundational contributors whose original implementations form the basis
  of this codebase (sorted alphabetically by surname).
* **README rewritten** as a PyBatis fork self-description that
  acknowledges the upstream lineage without naming it.
* **Project URLs migrated** from GitHub to https://gitee.com/pbatis/pbatis.
* **Maintenance policy.** This release is committed in full and serves
  as the v1.0.0 baseline. Subsequent PyBatis versions will diverge from
  upstream per the project's moderate-independence policy (see
  ``MEMORY.md`` in the ``.workbuddy/`` workspace directory).
