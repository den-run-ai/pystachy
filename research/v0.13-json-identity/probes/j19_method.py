# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: int) -> None:
        self.data: bytes = b" " * 3000
        self.pos = pos
        self.x = 2.5


kept: list[Any] = []


def same(label: str, a: Any, b: Any) -> None:
    print(label, a is b, a == b)


class Q:
    def __init__(self) -> None:
        self.s: str = "   abc  "
        self.pos = 0
        self.big = 10 ** 15

    def skip(self) -> int:
        i = self.pos
        n = len(self.s)
        while i < n and self.s[i] == " ":
            i += 1
        self.pos = i
        return i

    def keep(self) -> None:
        b = self.big
        c = b
        if c > 0:
            same("method copy", c, self.big)


q = Q()
print(q.skip(), q.pos)
q.keep()
