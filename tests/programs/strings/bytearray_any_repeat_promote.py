# pystachy: dynamic-any
# pystachy: python-int
# A bytearray held in Any repeated by a bool or an int held in Any, in a module that promotes
# ints: a bool counts as 0 or 1, as in CPython (#2121).
from typing import Any


def make(s: bytes) -> Any:
    return bytearray(s)


def num(n: int) -> Any:
    if n == 0:
        return True
    if n == 1:
        return False
    return 3


a: Any = make(b"ab")
print(a * num(0), a * num(1), a * num(2))
print(num(0) * a, num(1) * a, num(2) * a)
b: Any = make(b"xy")
b *= num(0)
print(b)
b *= num(2)
print(b)
b *= num(1)
print(b)
