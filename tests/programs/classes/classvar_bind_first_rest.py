# A subclass's ClassVar function whose first parameter takes the object (first: "G") and
# whose *rest takes the Callable's arguments binds the object where it is read through an
# object, as in CPython: through a base-class read, through the subclass, saved, and for a
# further subclass. The first parameter is annotated quoted and directly (#2073).
from typing import Callable, ClassVar


class G:
    f: ClassVar[Callable[[int], int]] = abs

    def __init__(self, tag: int) -> None:
        self.tag = tag


def quoted(first: "G", *rest: int) -> int:
    return first.tag * 100 + len(rest) * 10 + sum(rest)


def direct(first: G, *rest: int) -> int:
    return first.tag * 1000 + sum(rest)


class H(G):
    f: ClassVar[Callable[[int], int]] = quoted


class K(H):
    pass


class D(G):
    f: ClassVar[Callable[[int], int]] = direct


def call(g: G) -> int:
    return g.f(-3)


def through(h: H) -> int:
    return h.f(4)


print(call(G(1)), call(H(2)), call(K(3)), call(D(4)))
print(through(H(5)), through(K(6)))
m = H(7).f
print(m(2), m(-1))
h = H(8)
print(h.f == h.f, h.f(0))
saved: Callable[[int], int] = K(9).f
print(saved(5), D(2).f(7))
