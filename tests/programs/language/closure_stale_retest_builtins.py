# A closure's test of a variable of the function around it, made stale by a call while the owner
# (a generator) binds another int or float again (#2276): the read reaches a conditional
# expression, divmod(), min(), a list display, an annotated tuple and math.sqrt(). v0.14.0
# compiled these with the narrowed type; the stale read is tested again and keeps it.
import math
from typing import Iterator
LOG: list[str] = []


def note() -> None:
    LOG.append("n")


def add1(v: int) -> int:
    return v + 1


def chosen() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            z = x if x > 0 else 0
            return add1(z)
        return 0
    yield get()
    x = 4
    yield get()


def divided() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            q, r = divmod(x, 2)
            return q * 10 + r
        return 0
    yield get()
    x = 4
    yield get()


def least() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            return min(x, 5)
        return 0
    yield get()
    x = 9
    yield get()


def displayed() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            ys = [x, x]
            return sum(ys) + add1(ys[0])
        return 0
    yield get()
    x = 4
    yield get()


def paired() -> Iterator[int]:
    x: int | None = 3

    def get() -> int:
        if x is not None:
            note()
            t: tuple[int, str] = (x, "a")
            return t[0]
        return 0
    yield get()
    x = 4
    yield get()


def rooted() -> Iterator[float]:
    x: float | None = 4.0

    def get() -> float:
        if x is not None:
            note()
            return math.sqrt(x)
        return 0.0
    yield get()
    x = 9.0
    yield get()


print(list(chosen()), list(divided()), list(least()))
print(list(displayed()), list(paired()), list(rooted()), len(LOG))
