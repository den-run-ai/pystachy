# error: a loop over vars() or __dict__ of an Any value is not supported: loop over a copy, dict(vars(x)) (#489)
# pystachy: dynamic-any
# CPython's loop reads the live __dict__, which the body may change; a copy is what Pystachy gives
from typing import Any


class Point:
    def __init__(self) -> None:
        self.x = 1


p: Any = Point()
for k, v in vars(p).items():
    p.x = 2
    print(k, v)
