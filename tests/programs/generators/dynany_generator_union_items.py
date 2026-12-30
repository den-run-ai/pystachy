# pystachy: dynamic-any
# A loop over a generator that yields a float | bool stores each item as an Any value (#2280):
# the loop reads the item, a union, from the generator's promise as a word that no type declares,
# and tests its tag before it reads the float or the bool. The typed-IR check took the word's own
# int type for the union's members, so the test narrowed the union to none and the default check
# warned of the float's read ("union.payload needs tag float"), though the program printed what
# CPython prints. An int | str generator's items take the same path.
from collections.abc import Iterator
from typing import Any


def gen(n: float | bool) -> Iterator[float | bool]:
    yield n


def use(m: float | bool) -> list[Any]:
    out: list[Any] = []
    for v in gen(m):
        out.append(v)
    return out


def words(x: int | str) -> Iterator[int | str]:
    yield x
    yield x


def total(x: int | str) -> list[Any]:
    out: list[Any] = []
    for v in words(x):
        out.append(v)
    return out


print(use(2.5), use(True))
print(total(3), total("ab"))
