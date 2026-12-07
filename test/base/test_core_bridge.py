"""`pbatis.native()` / `pbatis.core` 的桥接测试。

原生扩展是可选的：没装就只验证"探测返回 None 且不影响其它功能"。
"""

import importlib
import json
import sqlite3

import pytest

import pbatis
from pbatis.testing import fixtures


def test_native_probe_is_optional():
    mod = pbatis.native()
    if mod is None:
        with pytest.raises(ImportError):
            importlib.import_module("pbatis.core")
        return
    assert hasattr(mod, "query_json")


def test_native_query_matches_python(tmp_path):
    mod = pbatis.native()
    if mod is None:
        pytest.skip("pbatis-core 未安装")

    path = tmp_path / "b.db"
    con = sqlite3.connect(path)
    con.execute("create table t (id integer, name text)")
    con.executemany("insert into t values (?,?)", [(1, "中文"), (2, None)])
    con.commit()
    con.close()

    import json

    raw = mod.query_json(
        f"sqlite:///{path}", "select id, name from t order by id"
    )
    assert json.loads(raw) == [
        {"id": 1, "name": "中文"},
        {"id": 2, "name": None},
    ]


class CorePoolTest(fixtures.TestBase):
    """core 的读/写默认复用同 dsn 的池。"""

    def _db(self, tmp_path):
        path = tmp_path / "pool.db"
        con = sqlite3.connect(path)
        con.execute("create table t (id integer, name text)")
        con.executemany("insert into t values (?,?)", [(1, "a"), (2, "b")])
        con.commit()
        con.close()
        return f"sqlite:///{path}"

    def test_query_json_reuses_one_pool(self, tmp_path):
        mod = pbatis.native()
        if mod is None:
            pytest.skip("pbatis-core 未安装")
        dsn = self._db(tmp_path)
        try:
            first = mod.query_json(dsn, "select id, name from t order by id")
            second = mod.query_json(dsn, "select id, name from t order by id")
            assert json.loads(first) == json.loads(second)
            assert list(mod._POOLS) == [(dsn, True, 8)]
        finally:
            mod.close_pools()

    def test_pooled_false_skips_cache(self, tmp_path):
        mod = pbatis.native()
        if mod is None:
            pytest.skip("pbatis-core 未安装")
        dsn = self._db(tmp_path)
        try:
            mod.query_json(dsn, "select id from t order by id", pooled=False)
            assert not mod._POOLS
        finally:
            mod.close_pools()

    def test_memory_dsn_is_not_pooled(self):
        mod = pbatis.native()
        if mod is None:
            pytest.skip("pbatis-core 未安装")
        assert mod._poolable("sqlite:///:memory:") is False
        assert mod._poolable("sqlite://") is False
        assert mod._poolable("sqlite:////tmp/x.db") is True
        assert mod._poolable("duckdb:////tmp/x.db") is False

    def test_query_arrow_roundtrip(self, tmp_path):
        mod = pbatis.native()
        if mod is None or not mod.arrow_available():
            pytest.skip("pbatis-core 未装或不支持 Arrow")
        pa = pytest.importorskip("pyarrow")
        ipc = pytest.importorskip("pyarrow.ipc")
        dsn = self._db(tmp_path)
        try:
            raw = mod.query_arrow(dsn, "select id, name from t order by id")
            table = ipc.open_stream(pa.BufferReader(raw)).read_all()
            assert table.column("id").to_pylist() == [1, 2]
            assert table.column("name").to_pylist() == ["a", "b"]
        finally:
            mod.close_pools()


class CoreArrowTest(fixtures.TestBase):
    """Arrow 能力探测：只问方言，不连库。"""

    def _core(self):
        if pbatis.native() is None:
            pytest.skip("pbatis-core 未安装")
        from pbatis import core

        return core

    def test_available_flag(self):
        core = self._core()
        assert core.arrow_available() is True

    def test_supports_arrow_per_dialect(self):
        core = self._core()
        if not hasattr(core, "supports_arrow"):
            pytest.skip("pbatis-core<0.9.1 没有 supports_arrow")
        assert core.supports_arrow("sqlite:///tmp/x.db") is True
        assert core.supports_arrow("postgresql://u:p@localhost/db") is True
        assert core.supports_arrow("mysql://u:p@localhost/db") is True

    def test_supports_arrow_false_for_clickhouse(self):
        core = self._core()
        if not hasattr(core, "supports_arrow"):
            pytest.skip("pbatis-core<0.9.1 没有 supports_arrow")
        assert core.supports_arrow("clickhouse://localhost:8123/db") is False
