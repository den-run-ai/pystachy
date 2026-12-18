# A function compiled for an int argument to a float parameter (#711) that calls itself before a
# return statement: the call is taken to return what the annotation says, a float, and the
# function then returns its int. The value the recursive call gave was read as that float
# (5e-324 for 1); the function is compiled again returning what its return statement gives
import enum


def keep(x: float, n: int) -> float:
    if n > 0:
        y = keep(x, n - 1)
        print(y, type(y).__name__)
    return x


def total(x: float, n: int) -> float:
    acc = x
    if n > 0:
        acc = acc + total(x, n - 1)
    return acc


class Level(enum.IntEnum):
    LOW = 1
    HIGH = 7


def top(level: int, n: int) -> int:
    if n > 0:
        inner = top(level, n - 1)
        print(type(inner).__name__, inner + n)
    return level


def unused(x: float, n: int) -> float:
    if n > 0:
        unused(x, n - 1)
    return x


print(keep(1, 2), keep(1.5, 1), keep(True, 1))
print(total(2, 3), total(0.5, 2))
print(top(Level.HIGH, 2).name, top(3, 1))
print(unused(4, 2) + 1)
