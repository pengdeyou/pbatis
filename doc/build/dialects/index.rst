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
    ..     **Fully tested in CI** indicates a version that is tested in the pbatis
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
| Actian Data Platform, Vector, Actian X, Ingres | pbatis-ingres_                    |
+------------------------------------------------+---------------------------------------+
| Amazon Athena                                  | pyathena_                             |
+------------------------------------------------+---------------------------------------+
| Amazon Aurora DSQL                             | aurora-dsql-pbatis_               |
+------------------------------------------------+---------------------------------------+
| Amazon DynamoDB                                | pydynamodb_                           |
+------------------------------------------------+---------------------------------------+
| Amazon Redshift (via psycopg2)                 | pbatis-redshift_                  |
+------------------------------------------------+---------------------------------------+
| Apache Drill                                   | pbatis-drill_                     |
+------------------------------------------------+---------------------------------------+
| Apache Druid                                   | pydruid_                              |
+------------------------------------------------+---------------------------------------+
| Apache Hive and Presto                         | PyHive_                               |
+------------------------------------------------+---------------------------------------+
| Apache Solr                                    | pbatis-solr_                      |
+------------------------------------------------+---------------------------------------+
| Clickhouse                                     | clickhouse-pbatis_                |
+------------------------------------------------+---------------------------------------+
| CockroachDB                                    | pbatis-cockroachdb_               |
+------------------------------------------------+---------------------------------------+
| CrateDB                                        | pbatis-cratedb_                   |
+------------------------------------------------+---------------------------------------+
| Databend                                       | databend-pbatis_                  |
+------------------------------------------------+---------------------------------------+
| Databricks                                     | databricks_                           |
+------------------------------------------------+---------------------------------------+
| Denodo                                         | denodo-pbatis_                    |
+------------------------------------------------+---------------------------------------+
| EXASolution                                    | pbatis_exasol_                    |
+------------------------------------------------+---------------------------------------+
| Elasticsearch (readonly)                       | elasticsearch-dbapi_                  |
+------------------------------------------------+---------------------------------------+
| Firebird                                       | pbatis-firebird_                  |
+------------------------------------------------+---------------------------------------+
| Firebolt                                       | firebolt-pbatis_                  |
+------------------------------------------------+---------------------------------------+
| Google BigQuery                                | pbatis-bigquery_                  |
+------------------------------------------------+---------------------------------------+
| Google Sheets                                  | gsheets_                              |
+------------------------------------------------+---------------------------------------+
| Greenplum                                      | pbatis-greenplum_                 |
+------------------------------------------------+---------------------------------------+
| HyperSQL (hsqldb)                              | pbatis-hsqldb_                    |
+------------------------------------------------+---------------------------------------+
| IBM DB2 and Informix                           | ibm-db-sa_                            |
+------------------------------------------------+---------------------------------------+
| IBM Netezza Performance Server [1]_            | nzalchemy_                            |
+------------------------------------------------+---------------------------------------+
| Impala                                         | impyla_                               |
+------------------------------------------------+---------------------------------------+
| Kinetica                                       | pbatis-kinetica_                  |
+------------------------------------------------+---------------------------------------+
| Microsoft Access (via pyodbc)                  | pbatis-access_                    |
+------------------------------------------------+---------------------------------------+
| Microsoft SQL Server (via python-tds)          | pbatis-pytds_                     |
+------------------------------------------------+---------------------------------------+
| Microsoft SQL Server (via turbodbc)            | pbatis-turbodbc_                  |
+------------------------------------------------+---------------------------------------+
| Mimer SQL                                      | pbatis-mimer_                     |
+------------------------------------------------+---------------------------------------+
| MonetDB                                        | pbatis-monetdb_                   |
+------------------------------------------------+---------------------------------------+
| MongoDB                                        | pymongosql_                           |
+------------------------------------------------+---------------------------------------+
| OceanBase                                      | oceanbase-pbatis_                 |
+------------------------------------------------+---------------------------------------+
| OpenGauss                                      | openGauss-pbatis_                 |
+------------------------------------------------+---------------------------------------+
| Rockset                                        | rockset-pbatis_                   |
+------------------------------------------------+---------------------------------------+
| SAP ASE (fork of former Sybase dialect)        | pbatis-sybase_                    |
+------------------------------------------------+---------------------------------------+
| SAP HANA                                       | pbatis-hana_                      |
+------------------------------------------------+---------------------------------------+
| SAP Sybase SQL Anywhere                        | pbatis-sqlany_                    |
+------------------------------------------------+---------------------------------------+
| Snowflake                                      | snowflake-pbatis_                 |
+------------------------------------------------+---------------------------------------+
| Teradata Vantage                               | teradatapbatis_                   |
+------------------------------------------------+---------------------------------------+
| TiDB                                           | pbatis-tidb_                      |
+------------------------------------------------+---------------------------------------+
| YDB                                            | ydb-pbatis_                       |
+------------------------------------------------+---------------------------------------+
| YugabyteDB                                     | pbatis-yugabytedb_                |
+------------------------------------------------+---------------------------------------+

.. [1] Supports version 1.3.x only at the moment.

.. _openGauss-pbatis: https://pypi.org/project/opengauss-pbatis
.. _rockset-pbatis: https://pypi.org/project/rockset-pbatis
.. _pbatis-ingres: https://gitee.com/ActianCorp/pbatis-ingres
.. _nzalchemy: https://pypi.org/project/nzalchemy/
.. _ibm-db-sa: https://pypi.org/project/ibm-db-sa/
.. _PyHive: https://gitee.com/dropbox/PyHive#pbatis
.. _teradatapbatis: https://pypi.org/project/teradatapbatis/
.. _pbatis-bigquery: https://pypi.org/project/pbatis-bigquery/
.. _pbatis-redshift: https://pypi.org/project/pbatis-redshift
.. _pbatis-drill: https://gitee.com/JohnOmernik/pbatis-drill
.. _pbatis-hana: https://gitee.com/SAP/pbatis-hana
.. _pbatis-solr: https://gitee.com/aadel/pbatis-solr
.. _pbatis_exasol: https://gitee.com/blue-yonder/pbatis_exasol
.. _pbatis-sqlany: https://gitee.com/sqlanywhere/pbatis-sqlany
.. _pbatis-mimer: https://pypi.org/project/pbatis-mimer
.. _pbatis-monetdb: https://gitee.com/MonetDB/pbatis-monetdb
.. _snowflake-pbatis: https://gitee.com/snowflakedb/snowflake-pbatis
.. _pbatis-pytds: https://pypi.org/project/pbatis-pytds/
.. _pbatis-cratedb: https://gitee.com/crate/pbatis-cratedb
.. _pbatis-access: https://pypi.org/project/pbatis-access/
.. _elasticsearch-dbapi: https://gitee.com/preset-io/elasticsearch-dbapi/
.. _pydruid: https://gitee.com/druid-io/pydruid
.. _gsheets: https://gitee.com/betodealmeida/gsheets-db-api
.. _pbatis-firebird: https://gitee.com/pauldex/pbatis-firebird
.. _pbatis-cockroachdb: https://gitee.com/cockroachdb/pbatis-cockroachdb
.. _pbatis-turbodbc: https://pypi.org/project/pbatis-turbodbc/
.. _pbatis-sybase: https://pypi.org/project/pbatis-sybase/
.. _firebolt-pbatis: https://pypi.org/project/firebolt-pbatis/
.. _pyathena: https://gitee.com/laughingman7743/PyAthena/
.. _pbatis-yugabytedb: https://pypi.org/project/pbatis-yugabytedb/
.. _impyla: https://pypi.org/project/impyla/
.. _databend-pbatis: https://gitee.com/datafuselabs/databend-pbatis
.. _pbatis-greenplum: https://gitee.com/PlaidCloud/pbatis-greenplum
.. _pbatis-hsqldb: https://pypi.org/project/pbatis-hsqldb/
.. _databricks: https://docs.databricks.com/en/dev-tools/pbatis.html
.. _clickhouse-pbatis: https://pypi.org/project/clickhouse-pbatis/
.. _oceanbase-pbatis: https://gitee.com/oceanbase/ecology-plugins/tree/main/oceanbase-pbatis-plugin
.. _pbatis-kinetica: https://gitee.com/kineticadb/pbatis-kinetica/
.. _pbatis-tidb: https://gitee.com/pingcap/pbatis-tidb
.. _ydb-pbatis: https://gitee.com/ydb-platform/ydb-pbatis/
.. _denodo-pbatis: https://pypi.org/project/denodo-pbatis/
.. _aurora-dsql-pbatis: https://pypi.org/project/aurora-dsql-pbatis/
.. _pydynamodb: https://pypi.org/project/pydynamodb/
.. _pymongosql: https://pypi.org/project/pymongosql/
