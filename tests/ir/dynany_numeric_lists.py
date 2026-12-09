# pystachy: dynamic-any
# Closed numeric functions read and store their typed numeric lists' plain slots (#1986): a list
# they build and keep, or one they only read numbers from, keeps no item objects. A function that
# may return an item, directly or through a loop's variable, or keeps one as Any still reads them.
from typing import Any


def built(n: int) -> int:
    xs: list[int] = []
    for i in range(n):
        xs.append(i * 3 + 1000)
    xs[0] = n
    t = 0
    for x in xs:
        t += x % 7
    return t + len(xs) + xs[-1]


def summed(xs: list[float]) -> float:
    t = 0.0
    for x in xs:
        t += x
    return t + xs[0]


def item(xs: list[int]) -> int:
    return xs[0]


def last(xs: list[int]) -> int:
    y = 0
    for x in xs:
        y = x
    return y


def kept(xs: list[int]) -> bool:
    a: Any = xs[0]
    b: Any = xs[1]
    return a is b


def escapes(n: int) -> list[int]:
    xs = [n]
    xs.append(n + 1)
    return xs
