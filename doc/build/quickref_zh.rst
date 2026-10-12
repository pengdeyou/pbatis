PyBatis 中文速查表
==================

一页纸覆盖最常用 API。配合 README.rst 一起使用。

----

安装
----

.. code-block:: bash

    pip install pybatis-plus
    pip install pybatis-plus[postgresql]      # psycopg 3
    pip install pybatis-plus[postgresql-asyncpg]
    pip install pybatis-plus[mysql]
    pip install pybatis-plus[sqlite-async]
    pip install pybatis-plus[mssql]
    pip install pybatis-plus[oracle]
    pip install pybatis-plus[sqlcipher]       # 加密 SQLite
    pip install pybatis-plus[asyncio]          # 异步支持

----

引擎
----

.. code-block:: python

    from pybatis import create_engine

    # 同步
    engine = create_engine(
        "postgresql+psycopg://user:pwd@host:5432/db",
        echo=True,                  # 打印 SQL
        pool_size=10,
        max_overflow=20,
        pool_recycle=3600,
        pool_pre_ping=True,
    )

    # 异步
    from pybatis.ext.asyncio import create_async_engine
    engine = create_async_engine("postgresql+asyncpg://user:pwd@host/db")

    # 事务
    with engine.begin() as conn:       # 自动 commit/rollback
        conn.execute(...)

    with engine.connect() as conn:    # 手动
        conn.execute(...)
        conn.commit()

----

Schema
------

.. code-block:: python

    from pybatis import (
        MetaData, Table, Column, Integer, String, Numeric,
        Boolean, DateTime, ForeignKey, UniqueConstraint, Index, func,
    )

    meta = MetaData()
    users = Table("users", meta,
        Column("id", Integer, primary_key=True),
        Column("name", String(50), nullable=False),
        Column("email", String(120), unique=True),
        Column("balance", Numeric(10, 2), default=0),
        Column("active", Boolean, default=True),
        Column("created_at", DateTime, server_default=func.now()),
    )

    meta.create_all(engine)        # 全部建表

----

查询
----

.. code-block:: python

    from pybatis import select, and_, or_, not_, func, between

    # 基础
    stmt = select(users).where(users.c.age > 18)

    # 多条件
    stmt = select(users).where(
        and_(
            users.c.age > 18,
            or_(users.c.city == "深圳", users.c.city == "广州"),
        )
    )

    # 范围
    stmt = select(products).where(products.c.price.between(50, 200))

    # IN
    stmt = select(users).where(users.c.id.in_([1, 2, 3]))

    # NULL
    stmt = select(users).where(users.c.email.is_(None))
    stmt = select(users).where(users.c.email.isnot(None))

    # LIKE
    stmt = select(users).where(users.c.name.like("张%"))

    # 排序 + 分页
    stmt = select(users).order_by(users.c.id.desc()).limit(20).offset(40)

    # 聚合
    stmt = select(
        users.c.city,
        func.count(users.c.id).label("cnt"),
    ).group_by(users.c.city).having(func.count(users.c.id) > 100)

    # DISTINCT
    stmt = select(users.c.city).distinct()

    # 子查询
    subq = select(func.max(orders.c.total)).scalar_subquery()
    stmt = select(orders).where(orders.c.total == subq)

----

写入
----

.. code-block:: python

    from pybatis import insert, update, delete

    # INSERT
    with engine.begin() as conn:
        conn.execute(insert(users).values(name="张三", email="a@x.com"))
        # 批量
        conn.execute(insert(users), [
            {"name": "李四", "email": "b@x.com"},
            {"name": "王五", "email": "c@x.com"},
        ])

    # UPDATE
    with engine.begin() as conn:
        conn.execute(
            update(users)
            .where(users.c.id == 1)
            .values(name="新名", active=False)
        )

    # DELETE
    with engine.begin() as conn:
        conn.execute(delete(users).where(users.c.id == 1))

----

联表
----

.. code-block:: python

    # INNER JOIN
    stmt = (
        select(users.c.name, addresses.c.city)
        .join(addresses, addresses.c.user_id == users.c.id)
    )

    # LEFT OUTER JOIN
    stmt = (
        select(users.c.name, addresses.c.city)
        .join(addresses, addresses.c.user_id == users.c.id, isouter=True)
    )

----

ORM 关系
--------

.. code-block:: python

    from pybatis.orm import (
        declarative_base, Mapped, mapped_column, relationship,
        selectinload, Session, sessionmaker,
    )
    from pybatis import Integer, String, ForeignKey

    Base = declarative_base()

    # 一对多
    class Author(Base):
        __tablename__ = "authors"
        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        books: Mapped[list["Book"]] = relationship(
            "Book", back_populates="author", cascade="all, delete-orphan"
        )

    class Book(Base):
        __tablename__ = "books"
        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
        author: Mapped["Author"] = relationship("Author", back_populates="books")

    # 多对多
    book_tag = Table("book_tag", Base.metadata,
        Column("book_id", Integer, ForeignKey("books.id"), primary_key=True),
        Column("tag_id", Integer, ForeignKey("tags.id"), primary_key=True),
    )

    class Book(Base):
        tags: Mapped[list["Tag"]] = relationship(
            "Tag", secondary=book_tag, back_populates="books"
        )

    # 一对一
    class User(Base):
        profile: Mapped["Profile"] = relationship(
            "Profile", back_populates="user", uselist=False
        )

----

Session 用法
------------

.. code-block:: python

    SessionLocal = sessionmaker(engine, expire_on_commit=False)

    with SessionLocal() as s:
        # 增
        s.add(User(name="张三"))
        s.commit()

        # 查
        u = s.get(User, 1)
        u = s.execute(select(User).where(User.name == "张三")).scalar_one()

        # 改
        u.name = "新名"
        s.commit()

        # 删
        s.delete(u)
        s.commit()

        # 批量
        s.bulk_save_objects([User(name=f"u{i}") for i in range(100)])
        s.commit()

----

异步 Session
------------

.. code-block:: python

    from pybatis.ext.asyncio import (
        create_async_engine, AsyncSession, async_sessionmaker,
    )

    engine = create_async_engine("postgresql+asyncpg://...")
    AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

    async with AsyncSessionLocal() as s:
        result = await s.execute(select(User))
        users = result.scalars().all()

----

雪花 ID
-------

.. code-block:: python

    from pybatis import Column, BigInteger
    from pybatis.ext.snowflake import SnowflakeID, snowflake_id

    # 1) 用类型 + default
    users = Table("users", MetaData(),
        Column("id", SnowflakeID, primary_key=True, default=snowflake_id),
    )

    # 2) 用工厂
    from pybatis.ext.snowflake import snowflake_column
    orders = Table("orders", MetaData(),
        snowflake_column("id", primary_key=True),
    )

    # 3) 直接生成
    from pybatis.ext.snowflake import snowflake_id, configure_default
    configure_default(worker_id=1, datacenter_id=1)
    uid = snowflake_id()

    # 4) 解析
    from pybatis.ext.snowflake import SnowflakeGenerator
    info = SnowflakeGenerator().parse(uid)
    info["datetime"]    # 生成时间
    info["worker_id"]   # 节点 ID
    info["sequence"]    # 毫秒内序号

    # 5) FastAPI
    from pybatis.ext.snowflake.fastapi import get_snowflake_id
    @app.post("/orders")
    def create(oid: int = Depends(get_snowflake_id)):
        return {"id": oid}

----

错误处理
--------

.. code-block:: python

    from pybatis import exc
    from pybatis.i18n import explain, explain_batch

    try:
        s.execute(...)
    except exc.PyBatisError as e:
        log.error(explain(e))        # 中文化错误信息
        # explain(e) -> "表 users 不存在" / "完整性约束违反：..."
        raise

----

JSON 加速（orjson）
------------------

.. code-block:: python

    from pybatis import create_engine
    from pybatis.util.fastjson import json_serializer, json_deserializer

    engine = create_engine(
        url,
        json_serializer=json_serializer,        # 11x 速度
        json_deserializer=json_deserializer,
    )

----

方言速查
--------

.. code-block:: python

    # SQLite
    create_engine("sqlite:///:memory:")
    create_engine("sqlite:///data/app.db")
    create_async_engine("sqlite+aiosqlite:///data/app.db")
    create_engine("sqlite+pysqlcipher://:pwd@/data.db")  # 加密

    # PostgreSQL
    create_engine("postgresql+psycopg://...")
    create_engine("postgresql+psycopg2://...")
    create_engine("postgresql+pg8000://...")
    create_async_engine("postgresql+asyncpg://...")

    # MySQL / MariaDB
    create_engine("mysql+pymysql://...")
    create_engine("mysql+mysqldb://...")
    create_engine("mysql+mysqlconnector://...")
    create_engine("mariadb+mariadbconnector://...")
    create_async_engine("mysql+aiomysql://...")

    # Oracle
    create_engine("oracle+oracledb://...")
    create_engine("oracle+cx_oracle://...")

    # MSSQL
    create_engine("mssql+pyodbc://...?driver=ODBC+Driver+18+for+SQL+Server")
    create_engine("mssql+pymssql://...")
    create_async_engine("mssql+aioodbc://...")

----

性能速查
--------

.. code-block:: python

    # 1. 批量 INSERT
    with engine.begin() as conn:
        conn.execute(insert(users), list_of_dicts)   # executemany 加速

    # 2. 预加载
    stmt = select(Author).options(selectinload(Author.books))

    # 3. 流式
    with engine.connect() as conn:
        result = conn.execution_options(stream_results=True).execute(stmt)
        for row in result:
            ...

    # 4. expire_on_commit=False
    SessionLocal = sessionmaker(engine, expire_on_commit=False)

    # 5. JSON 用 orjson（11x 速度）

----

调试
----

.. code-block:: python

    # 1. 打印 SQL
    engine = create_engine(url, echo=True)

    # 2. 慢查询
    from pybatis import event
    import time
    @event.listens_for(engine, "before_execute")
    def before(conn, clauseelement, *a, **kw):
        conn._t = time.time()
    @event.listens_for(engine, "after_execute")
    def after(conn, clauseelement, *a, **kw):
        if time.time() - conn._t > 0.5:
            log.warning(f"slow: {clauseelement}")

    # 3. EXPLAIN
    from pybatis import text
    plan = conn.execute(text("EXPLAIN ANALYZE SELECT ...")).fetchall()

----

反射（已有库 → 模型）
--------------------

.. code-block:: python

    from pybatis import MetaData, Table, create_engine, inspect

    engine = create_engine("postgresql+psycopg://localhost/db")
    meta = MetaData()
    meta.reflect(bind=engine)
    for t in meta.sorted_tables:
        print(t.name, list(t.c))

    # 用 inspect
    insp = inspect(engine)
    print(insp.get_table_names())
    print(insp.get_columns("users"))
