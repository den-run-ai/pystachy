# pystachy: dynamic-any
# A module that opts in, whose variable and field the importing program (dynany_identity_scope_stores.py),
# which does not, stores numbers into: each read here finds the number last stored
# (docs/dynamic-any.md#identity-scope).
from typing import Any

g: int = int("1000")
held: list[Any] = []


class Cell:
    def __init__(self, n: int) -> None:
        self.n = n


def hold_g() -> None:
    held.append(g)


def hold_n(c: Cell) -> None:
    held.append(c.n)


def show(c: Cell) -> str:
    a: Any = g
    b: Any = c.n
    return f"{a} {b} {a is g} {b is c.n} {held}"
