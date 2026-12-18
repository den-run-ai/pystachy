# pystachy: dynamic-any
# A closed numeric function whose locals swap by tuple assignment keeps each object
# it returns: the caller's argument, or a new number, as in CPython.
from typing import Any


def box(v: Any) -> Any:
    return v


def swap_back(n: int) -> int:
    a, b = 0, n
    a, b = b, a
    return a


def keep(n: int, m: int) -> int:
    a, b = n, m
    b, a = a, b
    return b


def twice(n: int) -> int:
    a, b = n, 0
    for _ in range(2):
        a, b = b, a
    return a


def fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, (a + b) % 1000003
    return a


def scaled(f: float) -> float:
    a, b = f, 0.0
    a, b = b, a
    return b


x = int("1000000007")
y = int("1000000009")
print(box(swap_back(x)) is box(x), box(keep(x, y)) is box(x), box(keep(y, x)) is box(x))
print(box(twice(x)) is box(x), box(twice(y)) is box(x))
r = fib(30)
print(r, box(r) is box(r), box(fib(30)) is box(fib(30)))
g = float("1e300")
print(box(scaled(g)) is box(g), box(scaled(g * 1.0)) is box(g))
nan = float("nan")
print(scaled(nan) in [nan], scaled(nan * 1.0) in [nan])
