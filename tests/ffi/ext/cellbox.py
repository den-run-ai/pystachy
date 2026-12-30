# pystachy: dynamic-any
# An exported function keeps a number that its closures take in a cell, which, in a program that
# opts in to dynamic Any, holds the number's object beside it for the closures that pass it on as
# an Any value (#2279). The function sized the cell by its own calling convention, which carries
# no such objects, and its closures read and wrote the object past the cell's one word: kept()
# returned 20.0, each closure call passing on the first number's object (v0.14.0).
from typing import Any
from ffi import export


def _same(a: Any, b: Any) -> bool:
    return a is b


def _keep(xs: list[Any], x: Any) -> None:
    xs.append(x)


@export
def rebound(n: float) -> float:
    def inner() -> bool:
        return _same(n, n)
    n = n * 2.0
    return n + (1.0 if inner() else 0.0)


@export
def written(k: int) -> int:
    total = k

    def add(x: int) -> None:
        nonlocal total
        total = total + x

    def same() -> bool:
        return _same(total, total)
    for i in range(5):
        add(i)
    return total * (2 if same() else 1)


@export
def kept(n: float) -> float:
    xs: list[Any] = []

    def keep() -> None:
        _keep(xs, n)
    for i in range(40):
        keep()
        n = n + 1.0
    t = 0.0
    for x in xs:
        t += x
    return t
