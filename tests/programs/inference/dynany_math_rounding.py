# pystachy: dynamic-any
# math.floor(), math.ceil() and math.trunc() of Any values run as CPython's: an int itself, a
# float's integer, an object's __floor__() (__ceil__(), __trunc__()) whatever it returns, or for
# floor() and ceil() its __float__() or else __index__(); other values raise CPython's errors.
import math
from typing import Any


class F:
    def __floor__(self) -> str:
        return "floored"

    def __ceil__(self) -> int:
        return 7

    def __trunc__(self) -> float:
        return 1.5


class R:
    def __float__(self) -> float:
        return 2.5


class N:
    def __index__(self) -> int:
        return 9


class Bare:
    pass


vals: list[Any] = [2.5, -2.5, 3, True, -0.0, 2.0**62, F(), R(), N()]
for v in vals:
    for fn in [math.floor, math.ceil]:
        print(fn.__name__, fn(v))
    if not isinstance(v, (R, N)):
        print("trunc", math.trunc(v))
for bad in ["s", None, Bare(), float("nan"), float("inf")]:
    b: Any = bad
    for g in [math.floor, math.ceil, math.trunc]:
        try:
            print(g(b))
        except (TypeError, ValueError, OverflowError) as error:
            print(type(error).__name__, error)
x: Any = 2.7
print(math.floor(x) + 1, math.ceil(x) * 2, math.trunc(-x))
