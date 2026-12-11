# Two protocol-annotated names for one object are that object: is, == and a dict's value
from typing import Protocol


class Named(Protocol):
    def name(self) -> str: ...


class N:
    def __init__(self, s: str) -> None:
        self.s = s

    def name(self) -> str:
        return self.s


a = N("a")
p: Named = a
q: Named = a
r: Named = N("a")
print(p is q, p is r, p == q, p == r, p is a)
seen: dict[int, Named] = {1: p}
print(seen[1] is a, [x is a for x in [p, q, r]])
