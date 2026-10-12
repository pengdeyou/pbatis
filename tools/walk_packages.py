import pkgutil

import pybatis

list(pkgutil.walk_packages(pybatis.__path__, pybatis.__name__ + "."))
