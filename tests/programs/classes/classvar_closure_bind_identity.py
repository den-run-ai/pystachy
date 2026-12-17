# Closures that a ClassVar holds bind to the object read through it, as CPython binds them,
# even where calling the bound closure is not supported (*args: int cannot take the object):
# each read is a fresh bound function, two closures of one factory stay distinct, and one
# closure read from two objects compares unequal. A stored bound method is not bound again.
# Only == and is are compared here; tests/deviations/classvar_unbindable_closure.py calls them,
# and tests/deviations/classvar_bound_read_is.py compares two reads of a def's function by is.
from typing import Callable, ClassVar


def make(n: int) -> Callable[[int], int]:
    def inner(*args: int) -> int:
        return n + len(args)
    return inner


def plain(*args: int) -> int:
    return len(args)


class G:
    go: ClassVar[Callable[[int], int]] = abs


class C(G):
    go: ClassVar[Callable[[int], int]] = make(10)


class P:
    go: ClassVar[Callable[[int], int]] = plain


class M:
    def __init__(self, n: int) -> None:
        self.n = n

    def add(self, x: int) -> int:
        return self.n + x


def read(g: G) -> Callable[[int], int]:
    return g.go


c = C()
d = C()
print(c.go == c.go, c.go is c.go, c.go == d.go, read(c) == c.go, read(c) == read(d))
saved = c.go
print(saved == c.go, saved is c.go, saved is saved, saved == read(c), saved == d.go)
C.go = make(30)
print(saved == c.go, saved is c.go, saved == read(c), c.go == c.go, c.go is c.go)
f = make(40)
C.go = f
again = c.go
C.go = f
print(again == c.go, again is c.go, again == d.go, again == saved)
p = P()
q = P()
kept = p.go
P.go = plain
print(p.go == p.go, p.go == q.go, kept == p.go)
m = M(5)
C.go = m.add
held = c.go
print(c.go == c.go, c.go is c.go, c.go == d.go, held is d.go, held == m.add, c.go(1))
