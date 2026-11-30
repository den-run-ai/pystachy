# pystachy: dynamic-any
# A math function of Any values converts each as CPython does once all are evaluated: a float
# parameter as PyFloat_AsDouble() takes it (a number, __float__() or __index__(), no str), an
# int parameter by the index protocol, with CPython's TypeError for anything else.
import math
from typing import Any


class F:
    def __float__(self) -> float:
        return 2.25


class X:
    def __index__(self) -> int:
        return 9


vals: list[Any] = [16, 2.25, True, F(), X(), "4", None, [1]]
for v in vals:
    for fn in [lambda a: math.sqrt(a), lambda a: math.isqrt(a), lambda a: math.pow(a, 2), lambda a: math.hypot(a, 4.0), lambda a: math.gcd(a, 6), lambda a: math.isfinite(a), lambda a: math.log(a, 2)]:
        try:
            print(fn(v), end=" ")
        except (TypeError, ValueError) as e:
            print(type(e).__name__ + ":" + str(e), end=" ")
    print()

# (a math function held in an Any value converts its arguments the same way)
sq: Any = math.sqrt
print(sq(16.0), sq(X()))
