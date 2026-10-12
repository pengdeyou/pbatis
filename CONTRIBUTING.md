# Contributing to PyBatis

PyBatis is an independent fork of an upstream ORM/Core SQL toolkit,
shipped under MIT. This document records the project's contribution
conventions.

---

## 1. 行为准则

礼貌、认真、建设性。参考上游社区的行为准则作为基线。

## 2. 我能贡献什么？

| 类型 | 适合度 |
|---|---|
| Bug 修复（任何模块） | ✅ 欢迎 |
| Tier A 模块增强 | ✅ **强烈欢迎**（这是 PyBatis 差异化主战场） |
| Tier B 模块选择性增强 | ✅ 欢迎 |
| Tier C 模块改动 | ⚠️ 需要先讨论（可能升级到 Tier A） |
| 文档改进 | ✅ 欢迎 |
| 性能优化（Tier A 优先） | ✅ 欢迎 |
| 测试覆盖补充 | ✅ 欢迎 |

## 3. 模块分级说明

详见 `ARCHITECTURE.md` 第 2 节。简短版本：

- **Tier A** — PyBatis 主战改造：`ext/asyncio/`、`util/typing.py`、`testing/`
- **Tier B** — 选择性增强：`dialects/postgresql/`、`engine/pool.py`
- **Tier C** — 保持同步：SQL 编译器、其他 dialect、`decl_api.py`

## 4. 开发环境

```bash
git clone https://gitee.com/pybatis/pybatis-plus
cd pybatis
pip install -e ".[tests-sqlite,asyncio]"
```

需要 Python 3.11+。

## 5. 测试约定

| 范围 | 命令 |
|---|---|
| 全套 SQLite | `pytest test/sql/ -n auto` |
| Tier A 单测 | `pytest test/ext/asyncio/test_greenlet_helpers.py` |
| 异步 | `pytest test/ext/asyncio/` |
| ORM 集成 | `pytest test/orm/`（单进程约 5 分钟）|

### WorkBuddy sandbox 注意

`test/conftest.py` 顶部有 sandbox safe-delete 适配 monkey-patch。生产 CI / Linux 环境运行时设：

```bash
export PYBATIS_TEST_NO_SAFE_DELETE=1
pytest ...
```

## 6. 提交规范

| 项 | 约定 |
|---|---|
| Commit message | `模块: 简短描述`（如 `asyncio: add batch helper`） |
| 单 PR 范围 | 一个 Tier A 改造 / 一个 bug fix / 一组文档改进 |
| 测试 | 新功能必须有测试覆盖 |
| CHANGES.rst | 在「下一个未发布版本」段加一行 |

## 7. 代码风格

- Python 3.11+ 语法（`X \| None`、`ParamSpec`、`TypeVarTuple`）
- 类型注解：公共 API 必须有；内部可选但推荐
- 行宽 79 字符（保留上游风格）
- `flake8` + `black` 兼容

## 8. 不做的事

- ❌ 不要在 PR 里塞入品牌字样的「不小心」提及上游项目名
- ❌ 不要改 Tier C 模块的逻辑而不升级到 Tier A
- ❌ 不要在 docstring 里贴大段从外部复制的代码块（除非明确标注来源）
- ❌ 不要修改 vendored 的 Cython 源文件（除非你懂 Cython 且维护对应 .pyx）

## 9. 联系方式

| 项 | 值 |
|---|---|
| 维护者 | pengdeyou <82176754@qq.com> |
| Issue | https://gitee.com/pybatis/pybatis-plus/issues |
| 远程 | https://gitee.com/pybatis/pybatis-plus |
