"""`pbatis.native()` / `pbatis.core` 的桥接测试。

原生扩展是可选的：没装就只验证"探测返回 None 且不影响其它功能"。
"""

import importlib
import sqlite3

import pytest

import pbatis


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
