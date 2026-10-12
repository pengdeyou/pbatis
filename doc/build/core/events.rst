.. _core_event_toplevel:

Core Events
===========

This section describes the event interfaces provided in
PyBatis Core.
For an introduction to the event listening API, see :ref:`event_toplevel`.
ORM events are described in :ref:`orm_event_toplevel`.

.. autoclass:: pybatis.event.base.Events
   :members:

Connection Pool Events
----------------------

.. autoclass:: pybatis.events.PoolEvents
   :members:

.. autoclass:: pybatis.events.PoolResetState
   :members:

.. _core_sql_events:

SQL Execution and Connection Events
-----------------------------------

.. autoclass:: pybatis.events.ConnectionEvents
    :members:

.. autoclass:: pybatis.events.DialectEvents
    :members:

Schema Events
-------------

.. autoclass:: pybatis.events.DDLEvents
    :members:

.. autoclass:: pybatis.events.SchemaEventTarget
    :members:

