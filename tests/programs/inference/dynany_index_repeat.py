# pystachy: dynamic-any
# A str, list or tuple repeated by an object held as an Any value: the count is the object's
# __index__(), which CPython's sequence_repeat asks for once no __mul__ or __rmul__ has taken
# the operation. An object without __index__ raises CPython's TypeError, and in place only the
# right operand counts: an object on the left raises (#1395).
from typing import Any


class Two:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def __index__(self) -> int:
        self.log.append("index")
        return 2


class Rep:
    def __rmul__(self, other: Any) -> str:
        return "rmul"

    def __index__(self) -> int:
        return 3


class Neg:
    def __index__(self) -> int:
        return -1


class Plain:
    pass


log: list[str] = []
two: Any = Two(log)
print([0] * two, "ab" * two, two * "ab", two * [1, 2], (1, 2) * two, two * ())
print(len(log))
xs: Any = [5, 6]
xs *= two
print(xs, len(log))
s: Any = "xy"
s *= two
print(s, len(log))
neg: Any = Neg()
print([1] * neg, "ab" * neg, neg * (1,))
rep: Any = Rep()
print([1] * rep, "z" * rep, rep * "z", rep * [0])
plain: Any = Plain()
try:
    print([0] * plain)
except TypeError as e:
    print(e)
try:
    print(plain * "ab")
except TypeError as e:
    print(e)
f: Any = 1.5
try:
    print((1,) * f)
except TypeError as e:
    print(e)
try:
    two *= [1]
except TypeError as e:
    print(e)
print(len(log))
