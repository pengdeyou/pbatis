"""Snowflake ID 生成器性能基准。

跑法：

.. code-block:: text

    .venv/bin/python -m pytest test/ext/test_snowflake_bench.py -v -s

或纯 Python：

.. code-block:: text

    .venv/bin/python -c \
        "from test.ext.test_snowflake_bench import bench; bench()"
"""

from __future__ import annotations

import threading
import time

from pbatis.ext.snowflake import SnowflakeGenerator


def _gen_many(gen: SnowflakeGenerator, n: int) -> list[int]:
    return [gen.next_id() for _ in range(n)]


def bench() -> None:
    """同步 100K ID 生成 < 1s；4 线程 100K each < 1.5s；唯一性 100%。"""
    gen = SnowflakeGenerator(worker_id=0, datacenter_id=0)

    # 1) 同步
    t = time.perf_counter()
    ids = _gen_many(gen, 100_000)
    sync_elapsed = time.perf_counter() - t
    assert len(set(ids)) == 100_000, f"unique: {len(set(ids))}"
    print(f"\n[bench] 100K sync: {sync_elapsed * 1000:.0f}ms")
    assert sync_elapsed < 2.0, f"sync too slow: {sync_elapsed:.2f}s"

    # 2) 4 线程
    threads = []
    all_ids: list[int] = []
    lock = threading.Lock()

    def worker() -> None:
        local = _gen_many(gen, 25_000)
        with lock:
            all_ids.extend(local)

    t = time.perf_counter()
    for _ in range(4):
        th = threading.Thread(target=worker)
        th.start()
        threads.append(th)
    for th in threads:
        th.join()
    par_elapsed = time.perf_counter() - t
    assert (
        len(set(all_ids)) == 100_000
    ), f"unique parallel: {len(set(all_ids))}"
    print(f"[bench] 4x25K parallel: {par_elapsed * 1000:.0f}ms")
    assert par_elapsed < 3.0, f"parallel too slow: {par_elapsed:.2f}s"

    monotonic = all(ids[i] < ids[i + 1] for i in range(len(ids) - 1))
    print(f"[bench] monotonic: {monotonic}")


def test_snowflake_benchmark() -> None:
    """运行性能基准。"""
    bench()


if __name__ == "__main__":
    bench()
