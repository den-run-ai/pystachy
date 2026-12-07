# pystachy: dynamic-any
# A star argument among other positional ones, through Any values: what is no iterable raises
# CPython's TypeError that names no callee ("Value after *") once the arguments before it are
# evaluated, and an iterable's items join the others in order. A closure's argument counts (its
# environment is no argument), and the list of three missing arguments.
from typing import Any


def f(a: int, b: int = 0, c: int = 0, d: int = 0) -> int:
    return a * 1000 + b * 100 + c * 10 + d


def outer(n: int) -> Any:
    def inner(a: int, b: int, c: int) -> int:
        return n + a + b + c

    return inner


def side(s: str) -> int:
    print("evaluated", s)
    return 1


g: Any = f
for x in [5, None, 1.5, [2, 3], (4,), {5: 6}, [2, 3, 4]]:
    v: Any = x
    try:
        print(g(side("first"), *v, side("last")))
    except TypeError as e:
        print("TypeError:", e)

h: Any = outer(10)
cases2: list[Any] = [(1,), (1, 2, 3, 4), (1, 2, 3)]
for args2 in cases2:
    a2: Any = args2
    try:
        print(h(*a2))
    except TypeError as e:
        print("TypeError:", e)
try:
    print(h())
except TypeError as e:
    print("TypeError:", e)
try:
    print(h(1, c=2, d=3))
except TypeError as e:
    print("TypeError:", e)
