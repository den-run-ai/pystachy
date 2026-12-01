# error: % formatting of vars() or __dict__ of an Any value is not supported: format a copy, dict(vars(x)) (#489)
# pystachy: dynamic-any
from typing import Any


class Point:
    def __init__(self) -> None:
        self.x = 1


p: Any = Point()
print("%(x)s" % vars(p))
