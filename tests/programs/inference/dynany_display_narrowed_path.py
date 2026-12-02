# pystachy: dynamic-any
# An item of a nested display reads an attribute that a test narrowed, after an item before it
# calls code that stores the attribute, in a module that compiles typing.Any as dynamic values.
# Each level decides from dry runs of its items whether it holds Any values; a dry run of an outer
# level compiles the inner items in order, where the call has voided the narrowing (#781). Taking
# the inner item's earlier dry-run type there made the outer display a typed list of lists, and
# rejected the append of a str that CPython runs
from typing import Any


class A:
    def __init__(self) -> None:
        self.a: int | None = 1


def clear(x: A) -> int:
    x.a = None
    return 0


def lists(x: A) -> None:
    if x.a is not None:
        out = [[clear(x), x.a], [2, 3]]
        out[1].append("s")
        print(out)


def deeper(x: A) -> None:
    if x.a is not None:
        out = [[[clear(x), x.a], [7]], [[2, 3]]]
        out[1][0].append("t")
        print(out)


def dicts(x: A) -> None:
    if x.a is not None:
        out = {"k": [clear(x), x.a], "m": [4]}
        out["m"].append("u")
        print(out)


def unvoided(x: A) -> None:
    # (nothing stores the attribute: the narrowing holds for each item)
    if x.a is not None:
        out = [[x.a, x.a + 1], [2, 3]]
        print(out, x.a + 1)


lists(A())
deeper(A())
dicts(A())
unvoided(A())
