# pystachy: dynamic-any
# P's initializer, which a call through Any needs, is compiled once the dispatcher of v.build()
# compiles R.build: the class needs no factory trial, and is constructed as CPython does.
from typing import Any
from servedmods import P, R


def f() -> None:
    C: Any = P
    v: Any = R()
    w = v.build()
    q = C(2)
    print(w.m(), q.m(), type(q).__name__)


f()
