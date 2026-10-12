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


PyBatis is an independent Python SQL toolkit and Object Relational Mapper,
maintained as a fork of a mature, industrial-strength ORM 2.x project and
shipped under the ``pybatis`` package name.


About This Project
------------------

PyBatis preserves the design and implementation of the source ORM 2.x
project (originally authored by Michael Bayer), then evolves independently
under the ``pybatis`` package name. Versioning was reset to ``1.0.0`` at
fork time so PyBatis versions no longer track the source project's
release numbers.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Source project
     - ORM 2.x (forked at the 2.1.5 release)
   * - Original author
     - Michael Bayer (``mike_mp@zzzcomputing.com``)
   * - Fork maintainer
     - pengdeyou (``82176754@qq.com``)
   * - License
     - MIT (preserved from the source project)
   * - Package name
     - ``pybatis`` on PyPI

All credit for the underlying library design, architecture, and most of
the implementation belongs to the original ORM 2.x team and its many
contributors over the years. The ``AUTHORS`` file lists the foundational
contributors in alphabetical order; see ``LICENSE`` for the full MIT
text.

.. note::

   PyBatis targets feature parity with the source project at the moment
   of fork (release 2.1.5). New development focuses on the Tier A
   modules documented in ``ARCHITECTURE.md``. For the most actively
   maintained upstream codebase, consider the source ORM 2.x project.


Major Features
--------------

PyBatis provides an industrial-strength Core and ORM, including:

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

Project documentation lives alongside the source:

* ``ARCHITECTURE.md`` — design decisions, module tiering policy,
  asyncio strategy, and operational conventions.
* ``CONTRIBUTING.md`` — how to file issues, submit patches, run the
  test suite, and follow the project's coding standards.
* ``CHANGES.rst`` — release notes for every PyBatis version.
* ``doc/build/`` — vendored API reference; will be slimmed to a curated
  subset in a future release.


Getting Help / Bug Reporting
----------------------------

* PyBatis issues: https://gitee.com/pybatis/pybatis/issues
* PyBatis discussions: https://gitee.com/pybatis/pybatis/issues
* Maintainer: pengdeyou <82176754@qq.com>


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
`PyBatis Code of Conduct <https://www.pybatis.org/codeofconduct.html>`_.


License
-------

PyBatis is distributed under the `MIT License
<https://www.opensource.org/licenses/mit-license.php>`_.

* Copyright (c) 2005-2026 PyBatis authors and contributors
  (original work — see ``AUTHORS``).
* Copyright (c) 2026 PyBatis fork maintainer and contributors
  (this fork).

Both the original work and the PyBatis-specific modifications are released
under the same MIT license terms.
