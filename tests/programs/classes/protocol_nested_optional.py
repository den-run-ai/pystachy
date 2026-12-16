# A protocol method returns another value of the same protocol, or None, walked until None
from typing import Protocol


class Node(Protocol):
    def value(self) -> int: ...

    def child(self) -> "Node | None": ...


class Leaf:
    def __init__(self, v: int) -> None:
        self.v = v

    def value(self) -> int:
        return self.v

    def child(self) -> "Node | None":
        return None


class Pair:
    def __init__(self, v: int, c: Node) -> None:
        self.v = v
        self.c = c

    def value(self) -> int:
        return self.v

    def child(self) -> "Node | None":
        return self.c


def walk(n: Node | None) -> list[int]:
    out: list[int] = []
    while n is not None:
        out.append(n.value())
        n = n.child()
    return out


print(walk(Pair(1, Pair(2, Leaf(3)))), walk(Leaf(7)), walk(None))
