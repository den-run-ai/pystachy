# A protocol method implemented by a callable field, called through the protocol with arguments
# whose evaluation runs no code and cannot fail: literals, a function's bound local variables (a
# closure's too, and a comprehension's) and a global variable. The entry reads the field when the
# call runs, after them, which CPython's earlier read cannot tell apart
# (protocol_field_unbound.py: a local that may be unbound is rejected)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return x + 1


def second(x: int) -> int:
    return x + 100


class C:
    def __init__(self) -> None:
        self.f: Callable[[int], int] = first


g = 7


def literal(p: P) -> int:
    return p.f(0) + p.f(-3)


def local(p: P, x: int) -> int:
    y = x * 2
    return p.f(y) + p.f(x)


def closure(p: P) -> int:
    n = 5

    def get() -> int:
        return n

    return p.f(n) + get() + sum([p.f(i) for i in range(3)])


def global_(p: P) -> int:
    return p.f(g)


c = C()
ps: list[P] = [c]
print(literal(ps[0]), local(ps[0], 5), closure(ps[0]), global_(ps[0]))
c.f = second
print(literal(ps[0]), local(ps[0], 5), closure(ps[0]), global_(ps[0]))
