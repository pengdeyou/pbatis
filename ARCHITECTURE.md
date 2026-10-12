# PyBatis Architecture

PyBatis 1.0.0 is an independent fork of an upstream ORM/Core SQL toolkit.
This document records the project's design decisions, module tiering
policy, and operational conventions so future contributors can extend
it without rediscovering the rationale.

---

## 1. 项目定位

| 项 | 状态 |
|---|---|
| 名称 | PyBatis |
| 包名 | `pybatis` |
| 版本起点 | 1.0.0 (2026-10-12)，独立版本号，不再跟随上游 |
| 协议 | MIT |
| 远程仓库 | https://gitee.com/pybatis/pybatis-plus |
| 维护者 | pengdeyou <82176754@qq.com> |

**继承**：1.0.0 的所有可运行代码来自 fork 自上游 ORM 2.x 工具包，仅品牌重命名，未做逻辑修改。

**独立策略**：本项目走「中度独立」路线 —— 选定的 Tier A 模块可以自由深度改造，其他模块保持与上游的行为对齐。

---

## 2. 模块分级（Tier A / B / C）

每个模块按「PyBatis 主动维护程度」分三档：

### Tier A — PyBatis 主战深度改造

模块由 PyBatis 团队主动维护，**不再自动跟随上游同步**。每次上游更新需手动评估 cherry-pick。

| 模块 | 改造方向 |
|---|---|
| `lib/pybatis/ext/asyncio/` | asyncio 深度优化、错误上下文穿透、metrics、原生 async 路径 |
| `lib/pybatis/util/typing.py` | 类型系统增强 |
| `lib/pybatis/testing/` | PyBatis 专属测试夹具 |

每个 Tier A 模块头部须标注 `# PyBatis-owned module (since v1.0.0)`。

### Tier B — 选择性增强

跟随上游同步，PyBatis 在不破坏 API 的前提下选择性增强。

| 模块 | 增强方向 |
|---|---|
| `lib/pybatis/dialects/postgresql/` | JSONB、pgvector、向量检索深度优化 |
| `lib/pybatis/engine/pool.py` | 自适应连接池、熔断 |

### Tier C — 保持同步

跟随上游同步，PyBatis **不动逻辑**，只允许品牌字样替换。

| 模块 | 备注 |
|---|---|
| `lib/pybatis/sql/compiler.py` | SQL 编译核心，复杂度高 |
| `lib/pybatis/dialects/{mysql,oracle,mssql,sqlite}/` | 多数据库支持 |
| `lib/pybatis/orm/decl_api.py` | 声明式 API 稳定 |

---

## 3. 兼容性策略

**零兼容性承诺。** 本项目是独立新项目，**不考虑与上游的 API 兼容**。

| 操作 | 是否允许 |
|---|---|
| 重构 Tier A 模块的公开 API | ✅ |
| 改变函数签名 | ✅ |
| 删除 deprecated 路径 | ✅ |
| 改 Tier C 模块的逻辑 | ❌（除非同时升级到 Tier A） |
| 修改 vendored 上游代码 | ❌（Tier C 范围内） |

---

## 4. asyncio 策略

PyBatis 沿用了上游基于 greenlet 的 asyncio 适配方案（用 sync API 包装出 async 表面）。这种方案：

| 优点 | 缺点 |
|---|---|
| 复用全部 sync 代码 | 栈跨 greenlet 边界时丢失 |
| 与上游 ORM 100% 兼容 | 取消语义模糊 |
| | 性能有 context switch 开销 |
| | 调试困难 |

### 优化方向

PyBatis 在 `lib/pybatis/ext/asyncio/_greenlet_helpers.py`（Tier A）下提供：

- **`async_context_preserving_spawn`**：在异常上附 `__pybatis_async_task__` 属性，让调试时知道是哪个 async task 触发的
- **`batch_in_greenlet`**：将多个 sync 调用合并到一次 greenlet context switch，减少开销
- **`GreenletMetrics`**：进程级 spawn 计数器，用于性能 profiling

未来计划：
- 池预热走原生 async（不阻塞 event loop）
- 原生 `aclose()` 路径

---

## 5. 公共 API 表面（Curated `__all__`）

`lib/pybatis/__init__.py` 的 `__all__` 列出**策划过的公开 API**。`from pybatis import *` 只会导入这些符号。

| 类别 | 数量 | 代表 |
|---|---|---|
| Engine / Connection | 8 | `create_engine`, `create_async_engine`, `URL` |
| Session | 6 | `Session`, `AsyncSession`, `sessionmaker` |
| Schema / Types | 30+ | `MetaData`, `Column`, `Integer`, `JSON`, `UUID` |
| SQL Expression | 30+ | `select`, `insert`, `func`, `case`, `cast`, `text` |
| ORM | 8 | `relationship`, `Mapped`, `declarative_base` |
| Pool / Inspection | 7 | `QueuePool`, `NullPool`, `inspect` |
| Submodules | 11 | `orm`, `sql`, `schema`, `types`, `dialects`, `ext` |

`__all__` 之外但仍可显式 import 的符号（如 `BaseRow`、`Compiled`、`Dialect`）属于「内部实现细节」，PyBatis 不保证其稳定性。

---

## 6. 文档体系

| 文件 | 用途 |
|---|---|
| `README.rst` | 项目介绍 + 安装 + 快速开始 |
| `ARCHITECTURE.md` | 本文档，设计决策 + 模块分级 |
| `CHANGES.rst` | 完整 changelog |
| `AUTHORS` | 维护者 + 基础贡献者列表 |
| `LICENSE` | MIT 全文 |
| `doc/build/` | API 参考文档（vendored 自上游，会按 Tier 策略更新） |

---

## 7. 测试策略

| 类别 | 命令 | 覆盖 |
|---|---|---|
| 核心 ORM | `pytest test/sql/` | xdist auto 跑 ~3 分钟 |
| Tier A 单元 | `pytest test/ext/asyncio/test_greenlet_helpers.py` | wrapper 单测 |
| 异步 | `pytest test/ext/asyncio/` | 需 aiosqlite + greenlet |
| Dialect | `pytest test/dialect/` | 各方言独立 |
| ORM 集成 | `pytest test/orm/` | 单进程跑 ~5 分钟 |

### WorkBuddy sandbox 注意

`test/conftest.py` 顶部有 sandbox safe-delete 适配 monkey-patch（`_pybatis_safe_remove`）。在生产环境运行测试时设 `PYBATIS_TEST_NO_SAFE_DELETE=1` 关闭。

---

## 8. 构建与发布

| 步骤 | 命令 |
|---|---|
| 本地开发装依赖 | `pip install -e ".[tests-sqlite]"` |
| 构建 wheel | `python -m build` |
| 发布到 PyPI | `twine upload dist/*` |
| 发布到 gitee | `git push origin main`（已配置 remote） |

---

## 9. 决策日志（高层）

| 日期 | 决策 |
|---|---|
| 2026-10-12 | 选定中度独立路线（Tier A/B/C） |
| 2026-10-12 | 版本号从 1.0.0 开始独立 |
| 2026-10-12 | 迁移到 gitee（不再是 GitHub） |
| 2026-10-12 | 0 处上游名残留（品牌完整清理） |
| 2026-10-12 | 第一个 Tier A 改造：asyncio 错误上下文穿透 |
