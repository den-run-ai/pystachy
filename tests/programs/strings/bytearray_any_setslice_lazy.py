# pystachy: dynamic-any
# A generator expression, range(), zip(), enumerate() or reversed() assigned to a slice of a
# bytearray held in Any is taken one item at a time, each checked before the next is asked for,
# as CPython's bytearray(v) takes it; a list held in Any takes them all first. The target and
# the bounds are evaluated after the iterator is made, and the bounds converted before its items.
from typing import Any


def value(x: int) -> int:
    print("value", x)
    return x


def anyval(x: int) -> Any:
    print("anyval", x)
    if x == 1:
        return "a"
    return x


class I:
    def __init__(self, n: int) -> None:
        self.n = n

    def __index__(self) -> int:
        print("index", self.n)
        return self.n


def target(a: Any) -> Any:
    print("target")
    return a


def gen(name: str, a: Any) -> None:
    try:
        target(a)[:] = (value(x) for x in [300, 65])
        print(name, a)
    except ValueError as e:
        print(name, "ValueError", e, a)


def bounds(name: str, a: Any) -> None:
    target(a)[I(0):I(1)] = (value(x) for x in [66, 67])
    print(name, a)


def anygen(name: str, a: Any) -> None:
    try:
        target(a)[:] = (anyval(x) for x in [1, 2])
        print(name, a)
    except TypeError as e:
        print(name, "TypeError", e, a)


def calls(name: str, a: Any) -> None:
    target(a)[:1] = range(65, 67)
    print(name, a)
    target(a)[:1] = reversed([67, 68])
    print(name, a)
    try:
        target(a)[:1] = zip([1, 2], [3, 4])
        print(name, a)
    except TypeError as e:
        print(name, "TypeError", e)
    try:
        target(a)[:1] = enumerate([5])
        print(name, a)
    except TypeError as e:
        print(name, "TypeError", e)


for f in [gen, bounds, anygen, calls]:
    f("bytearray", bytearray(b"xyz"))
    f("list", [7, 8, 9])
