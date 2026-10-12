======
PyBatis
======

.. image:: https://img.shields.io/pypi/v/pybatis
   :target: https://pypi.org/project/pybatis
   :alt: PyPI

.. image:: https://img.shields.io/pypi/pyversions/pybatis
   :target: https://pypi.org/project/pybatis
   :alt: Python Versions

.. image:: https://img.shields.io/badge/license-MIT-green
   :target: https://opensource.org/licenses/MIT
   :alt: License


PyBatis is a community-maintained fork of `SQLAlchemy <https://www.sqlalchemy.org/>`_,
the Python SQL Toolkit and Object Relational Mapper. PyBatis preserves the mature,
industrial-strength Core and ORM of upstream SQLAlchemy and evolves independently
under a new package name.


About This Fork
---------------

PyBatis is forked from upstream SQLAlchemy and re-released as an independently
versioned package.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Upstream
     - https://github.com/sqlalchemy/sqlalchemy
   * - Original author
     - Michael Bayer (``mike_mp@zzzcomputing.com``)
   * - Fork maintainer
     - pengdeyou (``82176754@qq.com``)
   * - License
     - MIT (preserved from upstream)
   * - Package name
     - ``pybatis`` on PyPI

All credit for the underlying library design, architecture, and most of the
implementation belongs to the SQLAlchemy team and its many contributors over
the years. The PyBatis fork is released under the same MIT license. See the
``LICENSE`` file for the full text and the ``AUTHORS`` file for the complete
attribution list.

.. note::

   PyBatis targets feature parity with upstream at the moment of fork. New
   development is expected to be limited in the near term; please prefer
   upstream for the most actively maintained codebase unless you specifically
   need PyBatis.


Major Features
--------------

PyBatis provides the same industrial-strength feature set as upstream
SQLAlchemy:

* **A full-featured ORM** built on the identity map, unit of work, and
  data mapper patterns. Domain models are constructed and manipulated
  naturally; changes are synchronized with the current transaction
  automatically.

* **A relationally-oriented query system** that exposes the full range of
  SQL capabilities — joins, subqueries, correlation, window functions,
  CTEs — in terms of the object model. Literal SQL escape hatches remain
  available at any time.

* **Comprehensive eager loading** for related collections and objects,
  with select-, joined-, and subquery-loading strategies plus per-query
  overrides.

* **A Core SQL construction system** with a Pythonic expression language,
  schema metadata, connection pooling, type coercion, and extensible
  custom types. Core is fully usable independently of the ORM.

* **Schema reflection and DDL generation.** Database schemas can be
  reflected into Python metadata in one step; the same metadata generates
  ``CREATE`` statements right back out.

* **Broad dialect support** including PostgreSQL, MySQL / MariaDB, Oracle,
  MSSQL, SQLite, and others, with both synchronous and ``asyncio`` APIs.


Design Philosophy
-----------------

* **SQL is the target, not the enemy.** PyBatis does not hide SQL behind
  objects. The ORM is a thin, well-defined mediation layer that lets the
  developer make every structural decision — joins, subqueries, column
  lists — while automating execution.

* **Core and ORM are separable.** Use the Core on its own as a database
  abstraction layer, or layer the ORM on top. Neither depends on the other
  for basic operation.

* **Bound parameters, never string interpolation.** Values are rendered
  as bound parameters by default. SQL injection is structurally prevented;
  query optimizers can cache plans effectively.

* **Transactions are explicit.** Nothing reaches permanent storage until
  ``commit()`` is called. PyBatis encourages a consistent unit-of-work
  boundary for every operation.

* **No implicit primary-key assumptions.** Composite and natural keys
  are first-class. Surrogate integer keys are common but never assumed.

* **Don't use the ORM if you don't need it.** The Core is a complete data
  access layer in its own right. Use whichever fits the problem.


Requirements
------------

* **Python 3.11 or later** (CPython or PyPy).
* ``typing-extensions >= 4.6.0`` (installed automatically).
* An optional DBAPI driver for your target database
  (see the extras below).


Installation
------------

Install PyBatis from PyPI:

.. code-block:: bash

   pip install pybatis

Install with an optional database driver:

.. code-block:: bash

   pip install pybatis[postgresql]    # psycopg v3
   pip install pybatis[mysql]         # mysqlclient
   pip install pybatis[pymysql]       # pure-Python MySQL
   pip install pybatis[oracle]
   pip install pybatis[mssql]
   pip install pybatis[sqlite]
   pip install pybatis[asyncio]       # greenlet-based async

The ``asyncio`` extra is a prerequisite for the ``aiopg``, ``aiomysql``,
``asyncmy``, and ``aiosqlite`` extras. See ``pyproject.toml`` for the
complete extras matrix.


Documentation
-------------

PyBatis-specific documentation is being assembled. Until it is published,
the upstream SQLAlchemy documentation is fully applicable to PyBatis:

* Upstream SQLAlchemy docs: https://docs.sqlalchemy.org
* PyBatis docs (TBD): https://www.pybatis.org/docs/


Getting Help / Bug Reporting
----------------------------

* PyBatis issues: https://gitee.com/pybatis/pybatis/issues
* PyBatis discussions: https://gitee.com/pybatis/pybatis/issues
* Upstream SQLAlchemy community: https://www.sqlalchemy.org/support.html


Development
-----------

Clone the repository and install in editable mode with the local SQLite
test extras:

.. code-block:: bash

   git clone https://gitee.com/pybatis/pybatis
   cd pybatis
   pip install -e ".[tests-sqlite]"

Run the test suite:

.. code-block:: bash

   pytest -q test/


Code of Conduct
---------------

PyBatis, like its upstream, places great emphasis on polite, thoughtful,
and constructive communication between users and developers. Until a
PyBatis-specific Code of Conduct is published, please follow the upstream
`SQLAlchemy Code of Conduct <https://www.sqlalchemy.org/codeofconduct.html>`_.


License
-------

PyBatis is distributed under the `MIT License
<https://www.opensource.org/licenses/mit-license.php>`_.

* Copyright (c) 2005-2026 SQLAlchemy authors and contributors
  (original work — see ``AUTHORS``).
* Copyright (c) 2026 PyBatis fork maintainer and contributors
  (this fork).

Both the original work and the PyBatis-specific modifications are released
under the same MIT license terms.
