.. _core_event_toplevel:

Core Events
===========

This section describes the event interfaces provided in
PyBatis Core.
For an introduction to the event listening API, see :ref:`event_toplevel`.
ORM events are described in :ref:`orm_event_toplevel`.

.. autoclass:: pbatis.event.base.Events
   :members:

Connection Pool Events
----------------------

.. autoclass:: pbatis.events.PoolEvents
   :members:

.. autoclass:: pbatis.events.PoolResetState
   :members:

.. _core_sql_events:

SQL Execution and Connection Events
-----------------------------------

.. autoclass:: pbatis.events.ConnectionEvents
    :members:

.. autoclass:: pbatis.events.DialectEvents
    :members:

Schema Events
-------------

.. autoclass:: pbatis.events.DDLEvents
    :members:

.. autoclass:: pbatis.events.SchemaEventTarget
    :members:

