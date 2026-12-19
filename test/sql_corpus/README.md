# SQL 语料测试（SQL Corpus）

一套**完整的 SQL 语句集**（157 条，覆盖 17 类写法）+ 基于它的三层测试。

语料本体在 `corpus.json`，**语言无关**（纯 SQL + 参数 + 期望值），
Java（jBatis）/ PHP（pbatis）/ Go（gbatis）侧可以直接复制同一份语料写对照测试。

```
test/sql_corpus/
├── corpus.json            # 语料本体（SQL 文本 / 参数 / 期望 / 方言）
├── loader.py              # 加载、语句构造、结果比较
├── test_sql_corpus.py     # ① 执行层（SQLite 真跑） ② 编译层（各方言渲染）
├── test_sql_corpus_orm.py # ③ ORM 对照层（表达式 API 表达同一批语句）
└── README.md
```

## 跨语言复用（同一份语料，四处执行）

语料本体是**语言无关**的，已被四处复用 —— 同一条 SQL 在 Python / Java / PHP / Go 上
跑出同样结果，形成跨语言强约束：

| 实现 | 位置 | 执行层 | 编译层 | ORM 对照层 | 说明 |
| --- | --- | --- | --- | --- | --- |
| Python | `test/sql_corpus/`（本目录） | 143 | 157 | 21 项 | 三层测试 |
| Java | `jbatis/jbatis-core/.../sqlcorpus/` + `jbatis/jbatis-orm/.../sqlcorpus/` | 143 | 157 | 11 项 | jBatis（自研新版），SQLite 真跑 |
| PHP | `php-pbatis/tests/SqlCorpusTest.php` + `SqlCorpusOrmTest.php` | 143（2 跳过） | 157 | 11 项 | 本机 SQLite 3.43 无 `CONCAT`（3.44+ 才有） |
| Go | `gbatis/sql_corpus_test.go` + `sql_corpus_orm_test.go` | 143 | 157 | 12 项 | gbatis v2，`modernc.org/sqlite`（纯 Go 驱动） |

**ORM 对照层**做什么：用各语言自己的 **ORM / 表达式 API** 表达同一批语句，
断言结果与语料 expect 完全一致（不重复写期望值）——
验证的不只是 SQL 本身，还有「这个 ORM 能否表达并正确执行这种写法」。

> Go 的 ORM 以实体为中心：`Find` 只做实体映射，聚合列（`COUNT(*) AS cnt`）、
> `GROUP BY + HAVING`、`IN 子查询`这类形态改用 `FindRows`（返回原始行，
> 按列名或按位置取）覆盖 —— v2.12.34 起 Go 侧与其它语言覆盖面基本对齐。

**编译层**做什么：同一批语句按目标方言渲染，验证
① 参数占位符转成方言**原生风格**（MySQL/SQLite `?`、PostgreSQL `$1`、Oracle `:1`、
SQL Server `@p1`）② 方言专属语法片段齐全（`expect_contains`）。
Java 侧用 `SqlPlaceholders.rewrite`，Go 侧用 `dialect.Placeholder(n)`，
PHP 侧用新增的 `Dialect::placeholderStyle()`。

> 语料副本各仓库各存一份（内容相同）。**改语料时四处同步**。
> Java 侧为了按位置取列，给 `Row` 加了 `values()`（同名列如 `SELECT u.id, o.id` 不被覆盖）。
> 四侧统一做法：命名参数 `:name` 改写成 `?` 位置参数，参数值按占位符出现顺序收集
> （对齐行为规范 B24 的核心约束）；结果按位置取列，避免同名列互相覆盖。

## 三层测试

| 层 | 做什么 | 规模 |
| --- | --- | --- |
| ① 执行层 | 每条语句在独立内存 SQLite 库上**真实执行**，断言行数 / 行内容 / 标量值，并用 `verify` 复查对数据的影响 | 143 条 |
| ② 编译层 | 同一批语句用 SQLite / MySQL / PostgreSQL / Oracle / SQL Server 方言**渲染**，验证参数样式转换与方言语法 | 157 条 |
| ③ ORM 对照层 | 用 PyBatis 表达式 / ORM API 表达同一批语句，断言**生成 SQL 含关键结构**且**结果与语料期望一致** | 21 项 |

## 覆盖矩阵

| 分类 | 条数 | 覆盖的写法 |
| --- | --- | --- |
| select | 5 | 投影、`SELECT *`、列别名、表别名、DISTINCT |
| where | 21 | `= <> > >= < <=`、LIKE / NOT LIKE / ESCAPE、IN / NOT IN、BETWEEN、IS NULL、AND / OR / NOT、优先级与括号 |
| order | 5 | 单列、多列混合方向、NULLS FIRST、别名排序、升降序 |
| paging | 3 | LIMIT、LIMIT + OFFSET、越界空集 |
| aggregate | 12 | COUNT(*) / COUNT(col) / COUNT(DISTINCT)、SUM / AVG / MIN / MAX、GROUP_CONCAT、GROUP BY、HAVING、GROUP BY 表达式、FILTER |
| join | 9 | INNER / LEFT / RIGHT / FULL OUTER / CROSS、自连接、三表链式、按关联列排序 |
| subquery | 7 | 标量子查询、IN / NOT IN、EXISTS / NOT EXISTS、派生表、相关子查询 |
| cte | 4 | 普通 CTE、多 CTE 串联、递归 CTE、递归 CTE 关联业务表 |
| setop | 4 | UNION / UNION ALL / INTERSECT / EXCEPT |
| window | 6 | ROW_NUMBER / RANK / DENSE_RANK / NTILE / LAG / LEAD、窗口累计求和 |
| expression | 18 | CASE（搜索式 / 简单式）、COALESCE、NULLIF、CAST、四则运算、`||`、CONCAT、字符串函数、数学函数、IIFE、NULL 参与运算、IN / BETWEEN 作谓词、COLLATE、空串 vs NULL、日期函数、JSON 函数 |
| dml | 17 | 单行 / 多行 / 省略列、INSERT…SELECT、RETURNING、UPSERT（DO NOTHING / DO UPDATE）、更新（条件 / 表达式 / 多列 / 无匹配）、删除（条件 / NULL / 全表 / 子查询）、INSERT OR REPLACE / IGNORE |
| ddl | 15 | 建表（约束 / 外键）、CTAS、索引（普通 / 唯一 / 复合）、视图、ALTER（加列 / 改名 / 改名表 / 删列）、DROP、临时表、生成列 |
| transaction | 4 | COMMIT、ROLLBACK、SAVEPOINT 部分回滚、更新回滚 |
| params | 9 | 命名参数（单个 / 重复 / 多个 / NULL / 布尔）、位置参数、expanding 列表参数、参数参与运算、executemany 批量 |
| metadata | 4 | PRAGMA table_info、列默认值、sqlite_master、非空约束列 |
| dialect | 14 | MySQL（ON DUPLICATE KEY、反引号、NOW()、LIMIT a,b、JSON_EXTRACT）、PostgreSQL（ILIKE、DISTINCT ON、FILTER、JSONB 运算符）、Oracle（FETCH FIRST、ROWNUM）、SQL Server（TOP、OFFSET/FETCH、IDENTITY） |

方言分布：portable 128 / sqlite 15 / mysql 5 / postgresql 4 / mssql 3 / oracle 2

## 运行

```bash
.venv/bin/python -m pytest test/sql_corpus -q          # 335 项
.venv/bin/python -m pytest test/sql_corpus -v          # 看每条语句的用例名
```

## 语料格式

```json
{
  "id": "join_left",
  "category": "join",
  "title": "LEFT JOIN 左连接（保留左表全部）",
  "dialect": "portable",
  "sql": "SELECT u.id, COUNT(o.id) AS cnt FROM t_user u LEFT JOIN t_order o ON o.user_id = u.id GROUP BY u.id ORDER BY u.id",
  "exec": "rows",
  "expect": {"rowcount": 5, "rows": [[1, 2], [2, 1], [3, 2], [4, 0], [5, 0]]},
  "verify": {"sql": "...", "exec": "rows", "expect": {"rows": []}}
}
```

| 字段 | 说明 |
| --- | --- |
| `exec` | `rows` / `scalar` / `execute` / `script`（多语句）/ `driver`（裸驱动）/ `executemany`（批量） |
| `params` | dict = 命名参数（`:name`）；list = 位置参数（`?`，走 `exec_driver_sql`） |
| `expr` | 表达式 API 构造（目前 `in_expanding`），用于 text() 表达不了的写法 |
| `expect` | `rowcount` / `rows` / `value` |
| `verify` | 执行后复查：可带 `setup` 前置语句 |
| `dialect` | `portable` / `sqlite`（执行层跑）/ `mysql` / `postgresql` / `oracle` / `mssql`（编译层跑） |
| `expect_contains` | 编译后必须出现的片段（参数样式、方言语法） |

## 实测发现（PyBatis 侧）

写这套语料时暴露的三个真实限制，已在语料/用例中标注：

1. **`text()` 不支持 expanding 列表参数**：`text("... IN :ids")` 不会展开成 `IN (?, ?)`，
   必须走表达式 API `col.in_(bindparam("ids", expanding=True))`（语料 `param_in_expanding` 用 `expr` 表达）。
2. **`Connection.execute()` 只接受 dict 参数**：位置参数（`?` + 序列）走 `exec_driver_sql` 才可用
   （语料 `param_positional_qmark` 用 `exec: driver` 表达）。
3. **表达式 API 没有 `Select.with_()`**：CTE 用 `select(...).add_cte(cte)`；
   `text()` 形式的 CTE 已在语料 `cte_*` 中覆盖。
