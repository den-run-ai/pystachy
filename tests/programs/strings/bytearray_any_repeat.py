# pystachy: dynamic-any
# Repetition of a bytearray held in Any, as CPython's: the count by __index__(), either operand
# order, a right operand's __rmul__ before the repeat, and sequence_repeat's TypeError for a
# count that is not an int; typed int * bytearray too (#2121).
from typing import Any


class Idx:
    def __index__(self) -> int:
        print("index")
        return 3


class R:
    def __rmul__(self, other: object) -> str:
        return "R.__rmul__"


def show(label: str, f) -> None:
    try:
        print(label, f())
    except TypeError as e:
        print(label, "TypeError", e)


def make(s: bytes) -> Any:
    return bytearray(s)


a: Any = make(b"z")
show("mul", lambda: a * Idx())
show("rmul", lambda: Idx() * a)
show("mul int", lambda: a * 2)
show("rmul int", lambda: 2 * a)
show("rmul true", lambda: True * a)
show("mul neg", lambda: a * -1)
show("str", lambda: "xy" * a)
show("list", lambda: [1] * a)
show("itself", lambda: a * a)
show("float", lambda: 2.5 * a)
show("none", lambda: None * a)
show("mul float", lambda: a * 2.5)
show("mul str", lambda: a * "x")
show("mul R", lambda: a * R())
b: Any = make(b"ab")
b *= Idx()
print("imul", b)
try:
    b *= R()
except TypeError as e:
    print("imul R", e)
print(b)


def typed() -> None:
    t = bytearray(b"ab")
    n = 3
    c = n * t
    c[0] = 90
    print(2 * t, 0 * t, -1 * t, c, t, t * 2 == 2 * t)


typed()
