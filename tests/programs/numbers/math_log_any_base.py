# pystachy: dynamic-any
# math.log(x, base) with an Any base takes x's logarithm, and its domain check, first: a
# nonpositive x raises CPython's ValueError without the base's __float__() running.
import math
from typing import Any


class Loud:
    def __float__(self) -> float:
        print("base converted")
        return 2.0


def base() -> Any:
    return Loud()


for x in [-1.0, 0.0, -3, 8.0, 8]:
    try:
        print(math.log(x, base()))
    except ValueError as e:
        print("ValueError", e)
v: Any = -2.5
try:
    print(math.log(v, base()))
except ValueError as e:
    print("ValueError", e)
