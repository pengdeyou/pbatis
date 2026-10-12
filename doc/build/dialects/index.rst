.. _dialect_toplevel:

Dialects
========

The **dialect** is the system PyBatis uses to communicate with various types of :term:`DBAPI` implementations and databases.
The sections that follow contain reference documentation and notes specific to the usage of each backend, as well as notes
for the various DBAPIs.

All dialects require that an appropriate DBAPI driver is installed.

.. _included_dialects:

Included Dialects
-----------------

.. toctree::
    :maxdepth: 1
    :glob:

    postgresql
    mysql
    sqlite
    oracle
    mssql

Supported versions for Included Dialects
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The following table summarizes the support level for each included dialect.

.. dialect-table:: **Supported database versions for included dialects**
  :header-rows: 1

Support Definitions
^^^^^^^^^^^^^^^^^^^

    .. Fully tested in CI
    ..     **Fully tested in CI** indicates a version that is tested in the pybatis
    ..     CI system and passes all the tests in the test suite.

.. glossary::

    Supported version
        **Supported version** indicates that most PyBatis features should work
        for the mentioned database version. Since not all database versions may be
        tested in the ci there may be some not working edge cases.

    Best effort
        **Best effort** indicates that PyBatis tries to support basic features on these
        versions, but most likely there will be unsupported features or errors in some use cases.
        Pull requests with associated issues may be accepted to continue supporting
        older versions, which are reviewed on a case-by-case basis.

.. _external_toplevel:

External Dialects
-----------------

Currently maintained external dialect projects for PyBatis include:

+------------------------------------------------+---------------------------------------+
| Database                                       | Dialect                               |
+================================================+=======================================+
| Actian Data Platform, Vector, Actian X, Ingres | pybatis-ingres_                    |
+------------------------------------------------+---------------------------------------+
| Amazon Athena                                  | pyathena_                             |
+------------------------------------------------+---------------------------------------+
| Amazon Aurora DSQL                             | aurora-dsql-pybatis_               |
+------------------------------------------------+---------------------------------------+
| Amazon DynamoDB                                | pydynamodb_                           |
+------------------------------------------------+---------------------------------------+
| Amazon Redshift (via psycopg2)                 | pybatis-redshift_                  |
+------------------------------------------------+---------------------------------------+
| Apache Drill                                   | pybatis-drill_                     |
+------------------------------------------------+---------------------------------------+
| Apache Druid                                   | pydruid_                              |
+------------------------------------------------+---------------------------------------+
| Apache Hive and Presto                         | PyHive_                               |
+------------------------------------------------+---------------------------------------+
| Apache Solr                                    | pybatis-solr_                      |
+------------------------------------------------+---------------------------------------+
| Clickhouse                                     | clickhouse-pybatis_                |
+------------------------------------------------+---------------------------------------+
| CockroachDB                                    | pybatis-cockroachdb_               |
+------------------------------------------------+---------------------------------------+
| CrateDB                                        | pybatis-cratedb_                   |
+------------------------------------------------+---------------------------------------+
| Databend                                       | databend-pybatis_                  |
+------------------------------------------------+---------------------------------------+
| Databricks                                     | databricks_                           |
+------------------------------------------------+---------------------------------------+
| Denodo                                         | denodo-pybatis_                    |
+------------------------------------------------+---------------------------------------+
| EXASolution                                    | pybatis_exasol_                    |
+------------------------------------------------+---------------------------------------+
| Elasticsearch (readonly)                       | elasticsearch-dbapi_                  |
+------------------------------------------------+---------------------------------------+
| Firebird                                       | pybatis-firebird_                  |
+------------------------------------------------+---------------------------------------+
| Firebolt                                       | firebolt-pybatis_                  |
+------------------------------------------------+---------------------------------------+
| Google BigQuery                                | pybatis-bigquery_                  |
+------------------------------------------------+---------------------------------------+
| Google Sheets                                  | gsheets_                              |
+------------------------------------------------+---------------------------------------+
| Greenplum                                      | pybatis-greenplum_                 |
+------------------------------------------------+---------------------------------------+
| HyperSQL (hsqldb)                              | pybatis-hsqldb_                    |
+------------------------------------------------+---------------------------------------+
| IBM DB2 and Informix                           | ibm-db-sa_                            |
+------------------------------------------------+---------------------------------------+
| IBM Netezza Performance Server [1]_            | nzalchemy_                            |
+------------------------------------------------+---------------------------------------+
| Impala                                         | impyla_                               |
+------------------------------------------------+---------------------------------------+
| Kinetica                                       | pybatis-kinetica_                  |
+------------------------------------------------+---------------------------------------+
| Microsoft Access (via pyodbc)                  | pybatis-access_                    |
+------------------------------------------------+---------------------------------------+
| Microsoft SQL Server (via python-tds)          | pybatis-pytds_                     |
+------------------------------------------------+---------------------------------------+
| Microsoft SQL Server (via turbodbc)            | pybatis-turbodbc_                  |
+------------------------------------------------+---------------------------------------+
| Mimer SQL                                      | pybatis-mimer_                     |
+------------------------------------------------+---------------------------------------+
| MonetDB                                        | pybatis-monetdb_                   |
+------------------------------------------------+---------------------------------------+
| MongoDB                                        | pymongosql_                           |
+------------------------------------------------+---------------------------------------+
| OceanBase                                      | oceanbase-pybatis_                 |
+------------------------------------------------+---------------------------------------+
| OpenGauss                                      | openGauss-pybatis_                 |
+------------------------------------------------+---------------------------------------+
| Rockset                                        | rockset-pybatis_                   |
+------------------------------------------------+---------------------------------------+
| SAP ASE (fork of former Sybase dialect)        | pybatis-sybase_                    |
+------------------------------------------------+---------------------------------------+
| SAP HANA                                       | pybatis-hana_                      |
+------------------------------------------------+---------------------------------------+
| SAP Sybase SQL Anywhere                        | pybatis-sqlany_                    |
+------------------------------------------------+---------------------------------------+
| Snowflake                                      | snowflake-pybatis_                 |
+------------------------------------------------+---------------------------------------+
| Teradata Vantage                               | teradatapybatis_                   |
+------------------------------------------------+---------------------------------------+
| TiDB                                           | pybatis-tidb_                      |
+------------------------------------------------+---------------------------------------+
| YDB                                            | ydb-pybatis_                       |
+------------------------------------------------+---------------------------------------+
| YugabyteDB                                     | pybatis-yugabytedb_                |
+------------------------------------------------+---------------------------------------+

.. [1] Supports version 1.3.x only at the moment.

.. _openGauss-pybatis: https://pypi.org/project/opengauss-pybatis
.. _rockset-pybatis: https://pypi.org/project/rockset-pybatis
.. _pybatis-ingres: https://github.com/ActianCorp/pybatis-ingres
.. _nzalchemy: https://pypi.org/project/nzalchemy/
.. _ibm-db-sa: https://pypi.org/project/ibm-db-sa/
.. _PyHive: https://github.com/dropbox/PyHive#pybatis
.. _teradatapybatis: https://pypi.org/project/teradatapybatis/
.. _pybatis-bigquery: https://pypi.org/project/pybatis-bigquery/
.. _pybatis-redshift: https://pypi.org/project/pybatis-redshift
.. _pybatis-drill: https://github.com/JohnOmernik/pybatis-drill
.. _pybatis-hana: https://github.com/SAP/pybatis-hana
.. _pybatis-solr: https://github.com/aadel/pybatis-solr
.. _pybatis_exasol: https://github.com/blue-yonder/pybatis_exasol
.. _pybatis-sqlany: https://github.com/sqlanywhere/pybatis-sqlany
.. _pybatis-mimer: https://pypi.org/project/pybatis-mimer
.. _pybatis-monetdb: https://github.com/MonetDB/pybatis-monetdb
.. _snowflake-pybatis: https://github.com/snowflakedb/snowflake-pybatis
.. _pybatis-pytds: https://pypi.org/project/pybatis-pytds/
.. _pybatis-cratedb: https://github.com/crate/pybatis-cratedb
.. _pybatis-access: https://pypi.org/project/pybatis-access/
.. _elasticsearch-dbapi: https://github.com/preset-io/elasticsearch-dbapi/
.. _pydruid: https://github.com/druid-io/pydruid
.. _gsheets: https://github.com/betodealmeida/gsheets-db-api
.. _pybatis-firebird: https://github.com/pauldex/pybatis-firebird
.. _pybatis-cockroachdb: https://github.com/cockroachdb/pybatis-cockroachdb
.. _pybatis-turbodbc: https://pypi.org/project/pybatis-turbodbc/
.. _pybatis-sybase: https://pypi.org/project/pybatis-sybase/
.. _firebolt-pybatis: https://pypi.org/project/firebolt-pybatis/
.. _pyathena: https://github.com/laughingman7743/PyAthena/
.. _pybatis-yugabytedb: https://pypi.org/project/pybatis-yugabytedb/
.. _impyla: https://pypi.org/project/impyla/
.. _databend-pybatis: https://github.com/datafuselabs/databend-pybatis
.. _pybatis-greenplum: https://github.com/PlaidCloud/pybatis-greenplum
.. _pybatis-hsqldb: https://pypi.org/project/pybatis-hsqldb/
.. _databricks: https://docs.databricks.com/en/dev-tools/pybatis.html
.. _clickhouse-pybatis: https://pypi.org/project/clickhouse-pybatis/
.. _oceanbase-pybatis: https://github.com/oceanbase/ecology-plugins/tree/main/oceanbase-pybatis-plugin
.. _pybatis-kinetica: https://github.com/kineticadb/pybatis-kinetica/
.. _pybatis-tidb: https://github.com/pingcap/pybatis-tidb
.. _ydb-pybatis: https://github.com/ydb-platform/ydb-pybatis/
.. _denodo-pybatis: https://pypi.org/project/denodo-pybatis/
.. _aurora-dsql-pybatis: https://pypi.org/project/aurora-dsql-pybatis/
.. _pydynamodb: https://pypi.org/project/pydynamodb/
.. _pymongosql: https://pypi.org/project/pymongosql/
