# Two reads of a function bound through a class attribute compare identical by is, as == does,
# where CPython makes a separate bound method on each read; see docs/language/compatibility.md
# ("Callables"). A closure that a ClassVar holds is the exception: each read is distinct, as in
# CPython (tests/programs/classes/classvar_closure_bind_identity.py).
from typing import Callable, ClassVar


def plain(*args: int) -> int:
    return len(args)


def make(n: int) -> Callable[[int], int]:
    def inner(*args: int) -> int:
        return n + len(args)
    return inner


class P:
    go: ClassVar[Callable[[int], int]] = plain


class H:
    go: Callable[[int], int] = make(10)


p = P()
kept = p.go
P.go = plain
h = H()
print(p.go == p.go, p.go is p.go, kept is p.go, h.go == h.go, h.go is h.go)
