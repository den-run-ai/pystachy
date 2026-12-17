# pystachy: dynamic-any
# A local's object keeps its id() until the local is bound again or its function returns, though
# only typed numeric code reads it after it crossed into Any: no later object takes its id (#2143)
import gc
from typing import Any


held: list[int] = []


class Node:
    pass


def note(x: Any) -> None:
    held.append(id(x))


def seen(x: Any) -> bool:
    return id(x) in held


def numbers(n: int) -> None:
    a = n + 5000
    note(a)
    gc.collect()
    print("number", sum([seen(n + 5000) for i in range(3000)]), a > 0)


def objects() -> None:
    a = Node()
    note(a)
    gc.collect()
    print("object", sum([seen(Node()) for i in range(3000)]))


numbers(1)
objects()
