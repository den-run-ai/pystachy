# A method read from a protocol value is called, now or later, compared with None, taken by
# map(), filter() and key=, and passed as a Callable through a lambda that calls it: its
# equality with other methods, and its own conversion to a Callable, are compilation errors
# (tests/errors/classes/protocol_method_*.py)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, n: int) -> int: ...


class C:
    def __init__(self, k: int) -> None:
        self.k = k

    def f(self, n: int) -> int:
        return self.k * n


class D:
    def f(self, n: int) -> int:
        return -n


def apply(g: Callable[[int], int], x: int) -> int:
    return g(x)


ps: list[P] = [C(3), D(), C(5)]
for p in ps:
    m = p.f
    print(m(2), p.f(4), m is not None, p.f != None, apply(lambda n: p.f(n), 6))
    print(list(map(p.f, [1, 2])), list(filter(p.f, [0, 1])), sorted([3, -1, 2], key=p.f), max([3, -1, 2], key=p.f))
