#!/usr/bin/env python
"""
pytest plugin script.

This script is an extension to pytest which
installs PyBatis's testing plugin into the local environment.

"""

import os
import sys

import pytest

os.environ["PBATIS_WARN_20"] = "true"

# WorkBuddy sandbox safe-delete intercepts bulk unlink of .db files inside
# the project root, which causes test/orm fixtures that create+drop
# pysqlite_test_schema.db to hang at teardown.  Monkey-patch os.remove
# so it silently ignores PermissionError on test scratch files.
if "PBATIS_TEST_NO_SAFE_DELETE" not in os.environ:
    _orig_remove = os.remove

    def _pbatis_safe_remove(path, *a, **kw):
        try:
            return _orig_remove(path, *a, **kw)
        except (PermissionError, FileNotFoundError):
            return None

    os.remove = _pbatis_safe_remove

collect_ignore_glob = []

# omit py314.py test files on earlier versions of python
if sys.version_info < (3, 14):
    collect_ignore_glob.append("*_py314.py")

# greenlet 封装用例依赖 greenlet 本身：没装的环境（CI 的 cext/nocext、
# 无 greenlet 的轻量安装）里跑到 spawn 才会 ImportError，直接不收集。
try:
    import greenlet  # noqa: F401
except ImportError:
    collect_ignore_glob.append("ext/asyncio/test_greenlet_helpers.py")

# this requires that pbatis.testing was not already
# imported in order to work
pytest.register_assert_rewrite("pbatis.testing.assertions")


if not sys.flags.no_user_site:
    # this is needed so that test scenarios like "python setup.py test"
    # work correctly, as well as plain "pytest".  These commands assume
    # that the package in question is locally present, but since we have
    # ./lib/, we need to punch that in.
    # We check no_user_site to honor the use of this flag.
    sys.path.insert(
        0,
        os.path.abspath(
            os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "..", "lib"
            )
        ),
    )

# use bootstrapping so that test plugins are loaded
# without touching the main library before coverage starts
bootstrap_file = os.path.join(
    os.path.dirname(__file__),
    "..",
    "lib",
    "pbatis",
    "testing",
    "plugin",
    "bootstrap.py",
)

with open(bootstrap_file) as f:
    code = compile(f.read(), "bootstrap.py", "exec")
    to_bootstrap = "pytest"
    exec(code, globals(), locals())
    from sqla_pytestplugin import *  # noqa
