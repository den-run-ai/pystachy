# pystachy: dynamic-any
# A typed bytes on the right of + of an Any value in a program that makes no bytearray, where
# every value raises CPython's TypeError, and of += there, which extends a list (#2235).
from typing import Any


def add(x: Any) -> None:
    try:
        print(x + b"ab")
    except TypeError as e:
        print("TypeError", e)


def extend(x: Any) -> None:
    try:
        x += b"ab"
        print(x)
    except TypeError as e:
        print("TypeError", e)


values: list[Any] = [[1], "s", (1,), 2, None, 1.5]
for v in values:
    add(v)
    extend(v)
