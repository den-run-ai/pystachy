# pystachy: dynamic-any
# A slice of a list held in Any assigned any value, and deleted, in a program that also assigns
# a slice of a bytearray held in Any: the list's slice is assigned as before (#2121).
from typing import Any


def pick(n: int) -> Any:
    if n == 0:
        return [1, 2, 3, 4]
    if n == 1:
        return ["a", "b"]
    if n == 2:
        return (7, 8)
    return "xy"


def of_bytearray() -> None:
    x: Any = bytearray(b"abc")
    x[1:2] = pick(0)
    print(x)
    try:
        x[0:1] = pick(1)
    except TypeError as e:
        print("TypeError", e)
    try:
        x[0:1] = pick(3)
    except TypeError as e:
        print("TypeError", e)
    x[0:1] = pick(2)
    print(x)


def of_list() -> None:
    a: Any = [0, 1, 2, 3, 4, 5]
    a[1:3] = pick(0)
    print(a)
    a[0:2] = pick(1)
    print(a)
    w: list[str] = ["p", "q"]
    a[2:4] = w
    print(a)
    a[:1] = pick(2)
    print(a)
    a[-1:] = pick(3)
    print(a)
    a[1:2] = bytearray(b"AB")
    print(a)
    del a[1:3]
    print(a)
    del a[::2]
    print(a)


of_bytearray()
of_list()
