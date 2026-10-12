.. _sqlite_toplevel:

SQLite
======

.. automodule:: pbatis.dialects.sqlite.base

SQLite Data Types
-----------------

As with all PyBatis dialects, all UPPERCASE types that are known to be
valid with SQLite are importable from the top level dialect, whether
they originate from :mod:`pbatis.types` or from the local dialect::

    from pbatis.dialects.sqlite import (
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

.. module:: pbatis.dialects.sqlite

.. autoclass:: DATETIME

.. autoclass:: DATE

.. autoclass:: JSON

.. autoclass:: JSONB

.. autoclass:: TIME

SQLite DML Constructs
-------------------------

.. autofunction:: pbatis.dialects.sqlite.insert

.. autoclass:: pbatis.dialects.sqlite.Insert
  :members:

.. _pysqlite:

Pysqlite
--------

.. automodule:: pbatis.dialects.sqlite.pysqlite

.. _aiosqlite:

Aiosqlite
---------

.. automodule:: pbatis.dialects.sqlite.aiosqlite


.. _pysqlcipher:

Pysqlcipher
-----------

.. automodule:: pbatis.dialects.sqlite.pysqlcipher
