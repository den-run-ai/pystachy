# pystachy: dynamic-any
# An Any local's object keeps the id() taken from it until the function returns, though nothing
# reads the local after id(): no later object takes that id() (#2143). (id() of a typed object is
# rejected: tests/errors/optimizations/opt_builtin_unsupported.py)
import gc
from typing import Any


class C:
    pass


def obj() -> None:
    x: Any = C()
    i = id(x)
    junk = [C() for k in range(50000)]
    gc.collect()
    n = 0
    for k in range(50000):
        y: Any = C()
        if id(y) == i:
            n += 1
    print("object", n, len(junk))


def in_list() -> None:
    xs: Any = [C()]
    i = id(xs)
    junk = [[k] for k in range(50000)]
    gc.collect()
    n = 0
    for k in range(50000):
        ys: Any = [k]
        if id(ys) == i:
            n += 1
    print("list", n, len(junk))


obj()
in_list()
