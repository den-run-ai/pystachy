# A math function given an object where it takes a float converts it as CPython's
# PyFloat_AsDouble() does: the object's __float__(), else its __index__() as a float, argument by
# argument in order; a None argument raises CPython's TypeError.
import math
from decimal import Decimal


class Meters:
    def __init__(self, v: float) -> None:
        self.v = v

    def __float__(self) -> float:
        print("float", self.v)
        return self.v


class Count:
    def __init__(self, n: int) -> None:
        self.n = n

    def __index__(self) -> int:
        print("index", self.n)
        return self.n


class Both:
    def __float__(self) -> float:
        return 2.5

    def __index__(self) -> int:
        return 7


def maybe(flag: bool) -> Meters | None:
    return Meters(4.0) if flag else None


print(math.isfinite(Meters(1.5)), math.isnan(Meters(float("nan"))), math.isinf(Meters(float("inf"))))
print(math.sqrt(Count(16)), math.atan2(Meters(1.0), Count(1)))
print(math.copysign(Count(3), Meters(-0.0)), math.fmod(Meters(7.5), 2.0))
print(math.sqrt(Both()), math.sqrt(Count(2**62)))
print(math.sqrt(maybe(True)))
try:
    math.sqrt(Meters(-1.0))
except ValueError as e:
    print("ValueError", e)
try:
    math.atan2(maybe(False), Count(1))
except TypeError as e:
    print("TypeError", e)
try:
    math.atan2(Count(1), maybe(False))
except TypeError as e:
    print("TypeError", e)
print(math.isfinite(Decimal("0.125")), math.isfinite(Decimal("Infinity")), math.isnan(Decimal("NaN")))
print(math.log(Decimal("100"), 10), math.exp(Decimal("0")))
try:
    math.isnan(Decimal("sNaN"))
except ValueError as e:
    print("ValueError", e)


class Plain:
    pass


class Scaled(Plain):
    def __float__(self) -> float:
        return 0.25


class Indexed:
    def __index__(self) -> int:
        return 9


class Floated(Indexed):
    def __float__(self) -> float:
        return 6.25


def root(o: Plain) -> float:
    return math.sqrt(o)


def root2(o: Indexed) -> float:
    return math.sqrt(o)


print(root(Scaled()), root2(Indexed()), root2(Floated()))
try:
    root(Plain())
except TypeError as e:
    print("TypeError", e)


# math.log(x, base) takes x's logarithm, and its domain check, before it converts base: a
# nonpositive x raises CPython's ValueError without base's __float__() running.
class Loud:
    def __float__(self) -> float:
        print("base converted")
        return 2.0


def log_of(x: float | int) -> None:
    try:
        print(math.log(x, Loud()))
    except ValueError as e:
        print("ValueError", e)


for x in [-1.0, 0.0, -3, 0, 8.0, 8]:
    log_of(x)
try:
    print(math.log(Meters(-4.0), Loud()))
except ValueError as e:
    print("ValueError", e)
print(math.log(float("nan"), Loud()), math.log(Meters(16.0), Loud()))
