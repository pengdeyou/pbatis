.. _sqlite_toplevel:

SQLite
======

.. automodule:: pybatis.dialects.sqlite.base

SQLite Data Types
-----------------

As with all PyBatis dialects, all UPPERCASE types that are known to be
valid with SQLite are importable from the top level dialect, whether
they originate from :mod:`pybatis.types` or from the local dialect::

    from pybatis.dialects.sqlite import (
        BLOB,
        BOOLEAN,
        CHAR,
        DATE,
        DATETIME,
        DECIMAL,
        FLOAT,
        INTEGER,
        NUMERIC,
        JSON,
        SMALLINT,
        TEXT,
        TIME,
        TIMESTAMP,
        VARCHAR,
    )

.. module:: pybatis.dialects.sqlite

.. autoclass:: DATETIME

.. autoclass:: DATE

.. autoclass:: JSON

.. autoclass:: JSONB

.. autoclass:: TIME

SQLite DML Constructs
-------------------------

.. autofunction:: pybatis.dialects.sqlite.insert

.. autoclass:: pybatis.dialects.sqlite.Insert
  :members:

.. _pysqlite:

Pysqlite
--------

.. automodule:: pybatis.dialects.sqlite.pysqlite

.. _aiosqlite:

Aiosqlite
---------

.. automodule:: pybatis.dialects.sqlite.aiosqlite


.. _pysqlcipher:

Pysqlcipher
-----------

.. automodule:: pybatis.dialects.sqlite.pysqlcipher
