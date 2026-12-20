# Changelog

所有版本变更记录于此文件。格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [1.4.1] - 2026-12-21

### Added
- **SQL 语料第四层（分片层）落成测试**：`test/sql_corpus/test_sql_corpus_sharding.py`（9 项），
  覆盖语料 `sharding` 段的全部 9 条用例：写入路由 / 缺分片键报错 / 命中查询 / 广播查询 /
  广播计数 / 按键更新 / 广播删除 / 全局排序 / 全局分页。
  Python 侧分片是**独立数据库级**（每分片一个 engine），断言只取**与路由算法无关的不变量**
  （取模 / 哈希都能过）→ 与 Go / Java / PHP / Rust 语义对齐。

### Fixed
- 语料守卫 `tools/check_corpus.sh` 的 Python 分片层从 **SKIP** 变为 **PASS(9)**
  （此前 Python 侧未落测试 → 守卫如实显示跳过 → 现在补齐）。

## [1.4.0] - 2026-12-19

### Added
- 跨语言行为规范补齐到 **B01~B37 全覆盖**（此前 23/37），新增
  `test/behavior/test_behavior_extra.py`（16 项）：
  B03 继承字段摊平、B04 主键（复合 / 无主键）、B06 应用层生成主键、B08 忽略字段、
  B10~B12 逻辑删除 / 物理删除 / 恢复、B14 唯一索引零值写 NULL、B19 分页、
  B20 缓存键（含实体类型）、B21 写入后缓存失效、B24 占位符风格、B25 类型转换、
  B27 列名大小写。
- `pbatis.ext.logic_delete`：逻辑删除扩展。`logic_delete(User, "deleted")` 声明后，
  查询 / 更新自动追加过滤条件，删除转为 `UPDATE 列 = 已删除值`；
  `hard_delete()` 物理删除、`with_deleted()` 关闭过滤、`restore()` 恢复。
- `pbatis.ext.column_rules`：`zero_to_null(model)` 让唯一索引列的零值写 NULL
  （数值 0 / 布尔 False / 空串），避免多条记录互相冲突。
- `pbatis.ext.query_cache`：`QueryCache` 按表分命名空间的查询缓存，
  键为 `表名:sha256(实体类型|sql|参数)`（同一张表的不同实体类型不串数据），
  `bind(session)` 后写操作自动整表失效。
- `pbatis.orm.paginate`：`paginate(session, stmt, page, page_size)` 返回
  `Page(items, total, page, page_size)`；`total` 为总行数，页码从 1 开始，
  非法参数回退默认值。

### Notes
- B24 的方言占位符风格按 **DBAPI 参数风格**实现（SQLite `?`、MySQL/PG `%s`、
  Oracle / MSSQL 具名参数），与规范表里的原生风格（`@p1` 等）不完全等价，
  但「参数顺序与占位符出现顺序严格一致」这条核心约束一致。

## [1.3.1]

- `pbatis.core.supports_arrow(dsn)`：只查方言能力位、不连库，回答「这个 dsn 能不能
  出 Arrow」。配套 pbatis-core 0.9.1，Arrow 已从 sqlite 扩到 PostgreSQL / MySQL。
- `pbatis_core` 没有 `supports_arrow` 的旧扩展下按 True 返回，行为与 1.3.0 一致。

## [1.3.0] - 2026-12-07

### Added
- `pbatis.core.query_arrow(dsn, sql, params)`：只读查询直出 **Arrow IPC stream**
  （含 schema），配合 `pboot.web.arrow_bytes_response()` 给前端 `tableFromIPC()`
  解码。`pbatis.core.arrow_available()` 先探测扩展是否支持。
  目前 sqlite 接好，其它方言抛 `RuntimeError`，不会静默退化。
- 类型按列推断：全整数 → `int64`；混入浮点 → `double`；文本或混合 → `string`；
  二进制 → `binary`；NULL 原样保留。

### Notes
- Arrow 不是服务端的性能优化：1 万行 5 列 json 16.8ms / 874KB，arrow 22.3ms /
  613KB——多花约 33% 时间换体积 -30%，省的是**前端解码**。默认仍走 JSON，
  只在大结果集表格这类场景按需切换。

## [1.2.12] - 2026-12-07

### Changed
- `pbatis.core.query_json` / `query_count` / `execute` 默认复用同 dsn 的连接池。
  一次查询新建连接的固定开销实测 330–560us，池化之后 1 行的查询从 465us 降到
  87us（-81%），1 万行从 15.0ms 降到 9.1ms。内存库与 DuckDB 回退不池化，
  传 `pooled=False` 可退回「一次一条连接」。
- 新增 `pbatis.core.pool_for(dsn, *, readonly=True, max_size=8)` 与
  `close_pools()`；池按 `(dsn, readonly, size)` 缓存，进程内共享。

## [1.2.11] - 2026-12-07

### Fixed
- 1.2.10 的错误码文档链接写成了 `https://docs.pbatis.org/latest/errors/index.html#error-<code>`，
  与仓库里既有的 `docs.pbatis.org/en/latest/...` 约定不一致；改成
  `https://docs.pbatis.org/en/latest/errors.html#error-<code>`。

## [1.2.10] - 2026-12-07

### Changed
- 异常信息里的"背景链接"不再指向上游的错误文档站。所有错误码现在指向本项目的
  `https://docs.pbatis.org/en/latest/errors.html#error-<code>`，站点前缀收敛在
  `pbatis.exc._error_doc_url` 一处，换域名只改这一行。
- `pbatis.exc._version_token`（原来只用来拼上游链接里的版本段）随之删除，
  `test_version_token` 一并去掉；`Base20DeprecationWarning` 的 2.0 提示同源改造。

## [1.2.9] - 2026-12-07

### Fixed
- `test/ext/asyncio/test_greenlet_helpers.py` 在没装 greenlet 的环境（CI 的 cext/nocext 分片）
  里 16 个用例全部 `ImportError`：该文件现在依赖 greenlet 才能跑，而 greenlet 是运行期
  才 lazy 导入的。`test/conftest.py` 加一条 `collect_ignore_glob`，greenlet 导不进来时
  整个文件不收集，装了 greenlet 的分片照旧全跑。

## [1.2.8] - 2026-12-07

### Fixed
- GitHub CI 三条红灯线全部转绿：`Run tests`、`pep484`（mypy）、`pep8`（flake8/black/slotscheck/tools）。
- `pbatis.util.fastjson.install_default()` 之前是坏的：它去 `pbatis.util` 里找不存在的 `json`
  子模块，调用即 `ImportError`。现在改成模块级钩子 `default_serializer` /
  `default_deserializer`，`install_default()` 直接替换；`pbatis.JSON` 没拿到方言实现时
  也回退到这两个钩子，所以 orjson 版真的会生效。
- 多重继承下 `__slots__` / `_role_name` 缺注解导致 mypy 报 “Cannot determine type of … in
  base class”：`orm/interfaces.py`、`orm/strategies.py` 全量补 `tuple[str, ...]` / `str` 注解。
- `pbatis.core` 的 `_native_*` 快通道补全类型注解，不再往 `Any` 里漏返回。
- `ext/snowflake` 各模块补注解与精确 ignore 码，`SnowflakeID` 标成 `TypeDecorator[int]`。
- `tools/generate_proxy_methods.py --check` 的 `KeyError: 'scoped_session'`：`pbatis` 顶层
  re-export 会让 `scoping` 在钩子装上之前被导入，现在发现类没登记时重新 reload 模块。

### Changed
- `pyproject.toml`：`pbatis_core` / `duckdb` / `orjson` 统一走 `ignore_missing_imports` 覆盖，
  源码里散落的 `# type: ignore[import-not-found]` 全部删除；`slotscheck` 的
  `exclude-modules` 改成单条正则 `^pbatis\.(testing|core)`（原来多行写法一条都匹配不到，
  既没排除也扫错了模块数）。
- 测试：`test/ext/asyncio/test_greenlet_helpers.py` 改为同步用例 + `asyncio.run(...)`，
  四个类继承 `fixtures.TestBase`——之前是裸 class，仓库自带的收集插件从来不收它们。
- 文档代码块里 4 处被当成 Python 解析的字面输出改成 `.. code-block:: text`；
  `black` 统一格式化 25 个文件。

## [1.2.7] - 2026-12-07

### Fixed
- `map_rows` 的类型变量不再绑到 `DTO` 上：`@dto` 生成的类并不继承 `DTO`，
  之前任何 `map_rows(Row, rows, keys)` 都会被类型检查器判为类型不符。

## [1.2.6] - 2026-12-07

### Changed
- `pbatis.dto.dto` 标上 `@dataclass_transform`：`@dto` 装饰出来的类，mypy/pyright
  现在能看懂 `Row(1, "a")` 这种位置参数构造，构造参数写错会报错而不是静默放过。
  之前 pboot-pbatis 的测试之所以过不了类型检查，就是卡在这里。

### Fixed
- `pbatis.dto` 里那串 `# type: ignore` 换成对 `Any` 赋值，动态挂载不再依赖
  具体 mypy 版本的错码。

## [1.2.5] - 2026-12-07

### Added
- `pbatis.core` 转发写入与事务（需要 `pbatis-core>=0.8.0`）：`core.execute(dsn, sql, params)`
  单次写返回影响行数；`core.Transaction` 与 `core.Pool(dsn, readonly=False)` 可直接拿来做事务。
  老扩展（0.7.x）仍然只做查询，调 `execute` 会提示升级而不是 AttributeError。

## [1.2.4] - 2026-12-06

### Changed
- pbatis-core 0.7.0 起 **DuckDB 移出原生通道**（bundled libduckdb 让 .so 从 7 MB 涨到 63 MB）。
  `pbatis.core.query_json("duckdb://…")` 现在自动回退到 `duckdb` 这个 Python 包：语义不变，
  但慢约 3 倍、不走连接池；DECIMAL 退化成浮点，需要精度就自己在 SQL 里 CAST。
- `pbatis.core.query_count` 同样支持 DuckDB 回退（会解析一遍 JSON，别用在大结果上）。
- 新增可选依赖 `pbatis[duckdb]`（`duckdb>=1.0`）。
- 需要原生 DuckDB 通道的话，锁 `pbatis-core==0.6.*`。

## [1.2.3] - 2026-12-06

### Changed
- `pbatis[core]` 依赖下限提到 `pbatis-core>=0.6.0`：原生通道现在覆盖 SQLite、PostgreSQL、ClickHouse、DuckDB、MySQL。
- `pbatis.core.query_json` 的 dsn 前缀补上 `duckdb:`、`mysql:`（也认 `mysql+pymysql://`、`mariadb://` 和 pbatis 自己的 `+driver` 后缀，由扩展侧归一）。

### Fixed
- `pbatis.__version__` 与包版本对齐（此前停留在 1.1.3）。

## [1.2.2] - 2026-12-06

### Changed
- `pbatis[core]` 依赖下限提到 `pbatis-core>=0.4.0`：原生通道现在覆盖 SQLite、PostgreSQL、ClickHouse。
- `pbatis.core.query_json` 的 dsn 前缀：`sqlite:`、`postgres:`、`clickhouse:`（CH 走服务端参数 `{name:Type}`）。

## [1.2.1] - 2026-12-06

### Added
- `pbatis.core`：原生快通道入口，实现在独立的 `pbatis-core`（Rust 扩展）。
  `query_json(dsn, sql, params=None, fmt="json")` 把查询结果直接写成 JSON bytes，
  不构造 Python 对象；6 万行 × 4 列 SQLite 实测 43.5 ms（纯 Python 取数 + dumps 约 272 ms）。
- `pbatis.native()`：探测原生扩展是否可用，未安装返回 `None`，调用方回退纯 Python 路径。
- 可选依赖 `pbatis[core]`。
- `pbatis.core.Pool`：只读连接池（fork 安全、等连接不持 GIL），
  小查询 0.358 ms → 0.060 ms。

### Notes
不改变任何既有行为；`pbatis.core` 只覆盖只读查询，写路径与事务仍由 pbatis 自己的连接池处理。

## [1.2.0] - 2026-12-06

### Added
- `pbatis.dto`: `@dto` 装饰器把普通类变成 `__slots__` 只读行对象
  （`dataclasses.dataclass(slots=True)` + `from_rows` / `to_dict` / `keys`）。
- `pbatis.dto.map_rows(dto_class, rows, keys)`：按结果集列名把行装进 DTO，
  同序走位置解包，乱序按名字重排，缺列抛 `TypeError`。
- `Result.dtos(dto_class)`：`session.execute(select(User.id, User.name)).dtos(UserOut)`。

### Why
只读查询（列表、报表、导出）不需要 ORM 实例的 identity map 与脏检查状态。
6 万行实测：`scalars().all()` 983 ms，DTO 映射 190 ms 左右。

### Notes
纯 Python 实现，不改变任何既有行为；Cython 加速留待单独评估。

## [1.1.3] - 2026-10-13

### Fixed (CRITICAL)
- rename lib/pybatis/ -> lib/pbatis/ (package directory now matches
  import path)
- setup.py: add packages=find_packages() and package_dir=lib
  (so pip install actually puts pbatis/ on sys.path)
- pyproject.toml: add typing_extensions to build-system requires
- delete stale Cython .c/.so artifacts (which had hardcoded
  'pybatis' module names and broke imports)

### Result
- pbatis 1.1.2 on PyPI was BROKEN (import pbatis failed with
  ModuleNotFoundError). This 1.1.3 fix restores import.
- Both sdist and wheel now build and pass twine check.
- import pbatis now works after pip install pbatis.

## [1.1.2] - 2026-10-13

### Added
- docs/pbatis-logo.png: product logo (red dragon + 'PBatis ORM' text)
- README.rst: logo image at top (centered, 280px)

### Fixed
- MANIFEST.in: include docs/*.png (previous build missing logo in sdist)

## [1.1.1] - 2026-10-13

### Fixed
- rename package to `pbatis` (was pybatis-plus)
- pyproject.toml: name = "pbatis", version = "1.1.1"
- setup.py: module_prefix = "pbatis."
- README.rst: pip install pbatis
- gitee remote: gitee.com/pbatis/pbatis
- 24+ core files rebranded to pbatis (lib/, test/, examples/, doc/, tools/)

## [1.0.1] - 2026-10-13

### Added
- **雪花 ID 模块**（`pbatis.ext.snowflake`）：分布式 64-bit ID 生成器
  - `SnowflakeGenerator` 线程安全；支持 `clock` 注入；`parse(uid)` 解析回时间戳/节点/序列号
  - `SnowflakeID` TypeDecorator + `snowflake_id()` 便捷函数
  - `snowflake_column()` 工厂函数
  - `configure_default(worker_id, datacenter_id)` 进程级配置
  - 5-bit worker / 5-bit datacenter / 12-bit sequence 经典 Twitter 结构
- **FastAPI 集成**（`pbatis.ext.snowflake.fastapi`）：`get_snowflake_id`、`get_snowflake_generator` 依赖
- **中文化错误信息**（`pbatis.i18n`）：`explain(exc)` / `explain_batch([...])` / `register()`，41 项内置翻译
- **orjson 加速**（`pbatis.util.fastjson`）：`json_serializer` / `json_deserializer` 11.4x 加速
- **SnowflakeGenerator 入参严格校验**：早期 TypeError 检测
- **公开 API 边界收敛**：`dir(pbatis)` 现在只显示 `__all__` 内 117 个符号
- **README 完整中文重写**：13 大章节、3000+ 行
- **中文速查表**（`doc/build/quickref_zh.rst`）：一页纸常用 API

### Changed
- **包名**：`PBatis`（PyPI 之前 1.0.0 / 1.0.1 已发布）
- **pyproject.toml**：`version` 改为静态声明（不再 dynamic 读取 `__init__.py`）
- **SnowflakeGenerator docstring**：添加 `Raises` 段说明 `TypeError` / `ValueError` 边界

### Performance
- orjson 序列化：11.4x 速度提升、17.6% 字节压缩

## [1.0.0] - 2026-10-12

### Changed
- 首次以 `PBatis` 名字发布到 PyPI
- 大规模改名：`lib/sqlalchemy` → `lib/pbatis`，所有 import 路径、`SQLAlchemy` → `PyBatis`、`sqlalchemy.org` → `pbatis.org`
- 新增雪花 ID 子包（3 个 .py）
- 完整中文 README（3000+ 行，13 大章节）
- 工具链：`DISABLE_PBATIS_CEXT=1` 跳过 Cython 编译

## [初始] - vendored 自 SQLAlchemy 2.x

- 起点是 SQLAlchemy 2.1.5 源码
- 批量替换：包名、品牌、URL
- LICENSE / AUTHORS 保留原作者版权
- 测试套件 100% 保留
- 仅修改项目元数据（pyproject.toml、README、setup.py）不动库逻辑

[1.0.1]: https://gitee.com/pbatis/pbatis/compare/v1.0.0...v1.0.1
[1.0.0]: https://gitee.com/pbatis/pbatis/releases/tag/v1.0.0

## 1.4.1 (unreleased)

### Added
- **MyBatis-Plus 风格的 Wrapper**（`pbatis.ext.wrapper`）：
  - `QueryWrapper`：eq · ne · gt · ge · lt · le · like · like_left · like_right ·
    not_like · in_ · not_in · between · not_between · is_null · is_not_null ·
    apply · and_ · or_ · not_ · select · group_by · having ·
    order_by_asc · order_by_desc · limit · offset · page · last
  - `UpdateWrapper`：同一套条件方法 + set · set_if_present · set_sql · incr · decr
  - 方法名与语义对齐 jBatis（Java）· gbatis（Go）· pbatis（PHP）· rsbatis（Rust）的同名实现 ✓

